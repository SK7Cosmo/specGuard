"""Trusted syntax worker. Its input contains text and an inert snapshot path."""

import ast
import io
import json
import re
import sys
import tokenize

MAX_NODES = 100_000
MAX_DEPTH = 256
MAX_RECORDS = 20_000
MAX_LABEL_LENGTH = 512
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
DECLARATIONS = (*FUNCTIONS, ast.ClassDef)
FACTORIES = {"FastAPI", "APIRouter"}
ROUTES = {
    "get",
    "post",
    "put",
    "patch",
    "delete",
    "head",
    "options",
    "trace",
    "api_route",
    "websocket",
}
OTHER_FRAMEWORKS = {
    "django",
    "flask",
    "starlette",
    "sanic",
    "bottle",
    "tornado",
    "falcon",
    "litestar",
    "aiohttp",
    "pyramid",
}


class ParseLimit(Exception):
    pass


class Source:
    def __init__(self, text):
        self.raw = text.encode("utf-8")
        self.lines = [0, *(match.end() for match in re.finditer(rb"\n", self.raw))]
        self.comments = {}
        self.signals = []
        reader = io.StringIO(text).readline
        # Token columns count Unicode code points. Map requested boundaries in
        # ascending order so a long line of strings stays linear.
        row = 0
        last_column = byte_column = 0
        line = ""

        def byte_offset(position):
            nonlocal row, last_column, byte_column, line
            next_row, column = position
            if row != next_row:
                row = next_row
                last_column = byte_column = 0
                line = self.raw[
                    self.lines[row - 1] : self.lines[row]
                    if row < len(self.lines)
                    else None
                ].decode("utf-8")
            byte_column += len(line[last_column:column].encode("utf-8"))
            last_column = column
            return self.lines[row - 1] + byte_column

        for count, token in enumerate(tokenize.generate_tokens(reader), 1):
            if count > MAX_NODES:
                raise ParseLimit
            if token.type not in (
                tokenize.COMMENT,
                tokenize.STRING,
                tokenize.FSTRING_MIDDLE,
            ):
                continue
            start, end = byte_offset(token.start), byte_offset(token.end)
            self.signals.append([start, end])
            if len(self.signals) > MAX_RECORDS:
                raise ParseLimit
            if (
                token.type == tokenize.COMMENT
                and token.string.strip() == "# specguard:sample"
            ):
                self.comments[token.start[0]] = start

    def span(self, node):
        return [
            self.lines[node.lineno - 1] + node.col_offset,
            self.lines[node.end_lineno - 1] + node.end_col_offset,
        ]

    def marked(self, node):
        start, end = self.span(node)
        previous = self.comments.get(node.lineno - 1)
        if (
            previous is not None
            and previous - self.lines[node.lineno - 2] == node.col_offset
            and not self.raw[self.lines[node.lineno - 2] : previous].strip()
            and not self.raw[self.lines[node.lineno - 1] : start].strip()
        ):
            return True
        inline = self.comments.get(node.end_lineno)
        return inline is not None and inline >= end and not self.raw[end:inline].strip()


def walk(nodes, *, bounded=False, descend_scopes=True):
    stack = [(node, 1) for node in reversed(nodes)]
    count = 0
    while stack:
        node, depth = stack.pop()
        count += 1
        if bounded and (count > MAX_NODES or depth > MAX_DEPTH):
            raise ParseLimit
        yield node
        if descend_scopes or not isinstance(node, (*DECLARATIONS, ast.Lambda)):
            stack.extend(
                (child, depth + 1)
                for child in reversed(list(ast.iter_child_nodes(node)))
            )


def import_bindings(node):
    if isinstance(node, ast.Import):
        for alias in node.names:
            yield alias.asname or alias.name.split(".")[0], alias.name, None
    elif isinstance(node, ast.ImportFrom):
        for alias in node.names:
            yield (
                alias.asname or alias.name,
                node.module if not node.level else None,
                alias.name,
            )


def module_bindings(tree):
    counts = {}
    for node in walk(tree.body, descend_scopes=False):
        names = [name for name, _, _ in import_bindings(node)]
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            names.append(node.id)
        if isinstance(node, DECLARATIONS):
            names.append(node.name)
        if (
            isinstance(node, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar))
            and node.name
        ):
            names.append(node.name)
        if isinstance(node, ast.MatchMapping) and node.rest:
            names.append(node.rest)
        for name in names:
            counts[name] = counts.get(name, 0) + 1
    imports = (
        {
            name: (module, item)
            for node in tree.body
            for name, module, item in import_bindings(node)
            if counts[name] == 1
        }
        if "*" not in counts
        else {}
    )
    return counts, imports


def imported_symbol(node, imports, module, symbols):
    if isinstance(node, ast.Name):
        origin, item = imports.get(node.id, (None, None))
        return origin == module and item in symbols
    return (
        isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and imports.get(node.value.id) == (module, None)
        and node.attr in symbols
    )


def route_receivers(tree, counts, imports):
    return {
        target.id
        for node in tree.body
        if isinstance(node, (ast.Assign, ast.AnnAssign))
        and isinstance(node.value, ast.Call)
        and imported_symbol(node.value.func, imports, "fastapi", FACTORIES)
        for target in (node.targets if isinstance(node, ast.Assign) else [node.target])
        if isinstance(target, ast.Name) and counts[target.id] == 1
    }


def route_decorator(decorator, receivers):
    if not isinstance(decorator, ast.Call):
        return None
    function = decorator.func
    if not (
        isinstance(function, ast.Attribute)
        and isinstance(function.value, ast.Name)
        and function.value.id in receivers
        and function.attr in ROUTES
    ):
        return None
    path = (
        decorator.args[0]
        if decorator.args
        else next(
            (item.value for item in decorator.keywords if item.arg == "path"), None
        )
    )
    if isinstance(path, ast.Constant) and isinstance(path.value, str):
        return function.attr.upper(), path.value
    return None


def stub(node):
    if isinstance(node, ast.Pass):
        return "fastapi-pass"
    if (
        isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Constant)
        and node.value.value is Ellipsis
    ):
        return "fastapi-ellipsis"
    if isinstance(node, ast.Raise) and node.cause is None:
        error = node.exc
        if isinstance(error, ast.Call) and not error.args and not error.keywords:
            error = error.func
        if isinstance(error, ast.Name) and error.id == "NotImplementedError":
            return "fastapi-not-implemented"
    return None


def literal(node):
    if isinstance(node, ast.Constant):
        return type(node.value) in (str, int, float, bool, type(None))
    if isinstance(node, (ast.List, ast.Tuple)):
        return all(literal(item) for item in node.elts)
    if isinstance(node, ast.Dict):
        return all(
            literal(key) and literal(value)
            for key, value in zip(node.keys, node.values)
        )
    return (
        isinstance(node, ast.UnaryOp)
        and isinstance(node.op, (ast.UAdd, ast.USub))
        and isinstance(node.operand, ast.Constant)
        and type(node.operand.value) in (int, float)
    )


def assertion_sites(function, source):
    """Locate direct single-line field-membership assertions in named tests."""
    if not isinstance(function, ast.FunctionDef) or function.decorator_list:
        return []
    sites = []
    for statement in function.body:
        if (
            not isinstance(statement, ast.Assert)
            or statement.lineno != statement.end_lineno
        ):
            continue
        expression = statement.test
        if (
            isinstance(expression, ast.Compare)
            and len(expression.ops) == 1
            and isinstance(expression.ops[0], (ast.In, ast.NotIn))
            and isinstance(expression.left, ast.Constant)
            and type(expression.left.value) is str
            and isinstance(expression.comparators[0], ast.Name)
            and statement.msg is None
        ):
            sites.append(source.span(statement))
    return sites


def inventory(path, text):
    # Normalize physical line endings without changing byte offsets. Offsets
    # for CRLF are retained because both bytes are still present in the buffer.
    text = re.sub(r"\r(?!\n)", "\n", text)
    raw = text.encode("utf-8")
    encoding, _ = tokenize.detect_encoding(io.BytesIO(raw).readline)
    if encoding != "utf-8":
        return {"notice": "unsupported-python-encoding"}
    tree = ast.parse(text, filename="<snapshot>", type_comments=False)
    nodes = walk([tree], bounded=True)
    unsupported = any_framework(nodes)
    source = Source(text)
    counts, imports = module_bindings(tree)
    receivers = route_receivers(tree, counts, imports)
    artifacts, findings, test_classes, assertions = [], [], [], []
    filename = path.rsplit("/", 1)[-1]
    is_test_file = filename.startswith("test_") or filename.endswith("_test.py")

    def add(node, kind, name, decorator=None, route=None, *, test_class=False):
        start, end = source.span(node)
        if decorator is not None:
            start = source.span(decorator)[0] - 1
        method, pattern = route if route else (None, None)
        if len(name) > MAX_LABEL_LENGTH or (
            pattern is not None and len(pattern) > MAX_LABEL_LENGTH
        ):
            raise ParseLimit
        artifacts.append([kind, name, method, pattern, start, end])
        if test_class:
            test_classes.append([start, end])

    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            is_test_class = (is_test_file and node.name.startswith("Test")) or any(
                imported_symbol(base, imports, "unittest", {"TestCase"})
                for base in node.bases
            )
            add(node, "python-class", node.name, test_class=is_test_class)
            if is_test_class:
                for method in node.body:
                    if isinstance(method, FUNCTIONS) and method.name.startswith(
                        "test_"
                    ):
                        add(method, "python-test", f"{node.name}.{method.name}")
        if not isinstance(node, FUNCTIONS):
            continue
        matched = [
            (decorator, route)
            for decorator in node.decorator_list
            if (route := route_decorator(decorator, receivers)) is not None
        ]
        if not matched:
            kind = (
                "python-test"
                if is_test_file and node.name.startswith("test_")
                else "python-function"
            )
            add(node, kind, node.name)
            if kind == "python-test":
                sites = assertion_sites(node, source)
                if sites:
                    assertions.append([source.span(node)[0], sites])
            continue
        for decorator, route in matched:
            add(node, "fastapi-route", node.name, decorator, route)
        if len(matched) > 1:
            # The function body is shared by all of these route artifacts.
            add(node, "python-function", node.name)
        body = (
            node.body[1:]
            if ast.get_docstring(node, clean=False) is not None
            else node.body
        )
        if len(body) == 1 and (rule := stub(body[0])):
            findings.append([rule, *source.span(body[0])])
        for statement in walk(body, descend_scopes=False):
            if (
                isinstance(statement, ast.Return)
                and source.marked(statement)
                and literal(statement.value)
            ):
                findings.append(["sample-literal-response", *source.span(statement)])
    record_count = len(artifacts) + len(findings) + len(source.signals)
    if record_count + sum(len(sites) for _, sites in assertions) > MAX_RECORDS:
        raise ParseLimit
    return {
        "artifacts": artifacts,
        "findings": findings,
        "signals": source.signals,
        "outside": unsupported,
        "test_file": is_test_file,
        "test_classes": test_classes,
        "assertions": assertions,
    }


def any_framework(nodes):
    unsupported = False
    for node in nodes:
        unsupported |= any(
            module and module.split(".")[0] in OTHER_FRAMEWORKS
            for _, module, _ in import_bindings(node)
        )
    return unsupported


def main():
    if sys.platform != "win32":
        import resource

        limit = 1024**3
        _, hard = resource.getrlimit(resource.RLIMIT_AS)
        if hard != resource.RLIM_INFINITY:
            limit = min(limit, hard)
        resource.setrlimit(resource.RLIMIT_AS, (limit, hard))
    for record in sys.stdin.buffer:
        path, text = json.loads(record)
        try:
            result = inventory(path, text)
        except (SyntaxError, tokenize.TokenError, UnicodeError):
            result = {"notice": "malformed-syntax"}
        except (ParseLimit, RecursionError, MemoryError):
            result = {"fatal": "parser-resource-limit"}
        sys.stdout.buffer.write(
            json.dumps(result, ensure_ascii=True).encode("ascii") + b"\n"
        )
        sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
