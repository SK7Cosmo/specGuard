"use strict";

const readline = require("node:readline");
const ts = require(process.argv[2]);
const { parse: parseJavaScript } = require(process.argv[3]);
if (ts.version !== "5.9.3") process.exit(2);

const MAX_NODES = 100_000;
const MAX_DEPTH = 256;
const MAX_RECORDS = 20_000;
const MAX_LABEL_LENGTH = 512;
const kinds = { ".ts": ts.ScriptKind.TS, ".tsx": ts.ScriptKind.TSX,
  ".js": ts.ScriptKind.JS, ".jsx": ts.ScriptKind.JSX,
  ".mts": ts.ScriptKind.TS, ".cts": ts.ScriptKind.TS,
  ".mjs": ts.ScriptKind.JS, ".cjs": ts.ScriptKind.JS };
const javascriptModes = new Map([
  [".js", "unambiguous"], [".jsx", "unambiguous"],
  [".mjs", "module"], [".cjs", "commonjs"],
]);
const methods = new Set(["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]);
const controls = new Set(["button", "input", "select", "textarea", "form", "a", "option", "label", "summary"]);
const events = new Set(["onClick", "onDoubleClick", "onChange", "onInput", "onSubmit", "onReset",
  "onKeyDown", "onKeyUp", "onPointerDown", "onPointerUp", "onMouseDown", "onMouseUp", "onFocus", "onBlur"]);
const testPackages = new Set(["vitest", "@jest/globals", "node:test", "@playwright/test"]);
const otherFrameworks = new Set(["vue", "nuxt", "svelte", "@sveltejs/kit", "@angular/core",
  "solid-js", "preact", "express", "koa", "hono", "fastify", "@nestjs/core", "astro"]);

class ParseLimit extends Error {}

function syntaxNodes(root) {
  const nodes = [];
  const pending = [[root, 1]];
  while (pending.length) {
    const [node, depth] = pending.pop();
    if (nodes.length >= MAX_NODES || depth > MAX_DEPTH) throw new ParseLimit();
    nodes.push(node);
    const children = [];
    ts.forEachChild(node, (child) => { children.push(child); });
    for (let i = children.length - 1; i >= 0; i--) pending.push([children[i], depth + 1]);
  }
  return nodes;
}

function literal(node) {
  if (!node) return false;
  if (ts.isParenthesizedExpression(node)) return literal(node.expression);
  if (ts.isStringLiteral(node) || ts.isNumericLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node)) return true;
  if ([ts.SyntaxKind.TrueKeyword, ts.SyntaxKind.FalseKeyword, ts.SyntaxKind.NullKeyword].includes(node.kind)) return true;
  if (ts.isPrefixUnaryExpression(node)) {
    return [ts.SyntaxKind.PlusToken, ts.SyntaxKind.MinusToken].includes(node.operator)
      && ts.isNumericLiteral(node.operand);
  }
  if (ts.isArrayLiteralExpression(node)) return node.elements.every(literal);
  return ts.isObjectLiteralExpression(node) && node.properties.every((property) =>
    ts.isPropertyAssignment(property) && !ts.isComputedPropertyName(property.name) && literal(property.initializer));
}

function functionValue(node) {
  if (!node) return undefined;
  while (ts.isParenthesizedExpression(node)) node = node.expression;
  return ts.isFunctionDeclaration(node) || ts.isFunctionExpression(node) || ts.isArrowFunction(node)
    ? node : undefined;
}

function hasModifier(node, kind) {
  return node.modifiers?.some((modifier) => modifier.kind === kind);
}

function lexicalScope(node, functionScoped = false) {
  while (node && !ts.isSourceFile(node)) {
    if (ts.isFunctionLike(node) || (!functionScoped && (ts.isBlock(node) || ts.isCatchClause(node)
        || ts.isCaseBlock(node) || ts.isModuleBlock(node) || ts.isForStatement(node)
        || ts.isForInStatement(node) || ts.isForOfStatement(node)))) {
      return node;
    }
    node = node.parent;
  }
  return node;
}

function forEachWriteTarget(target, visit) {
  if (ts.isIdentifier(target)) {
    visit(target);
  } else if (ts.isParenthesizedExpression(target) || ts.isNonNullExpression(target)
      || ts.isAsExpression(target) || ts.isTypeAssertionExpression(target)) {
    forEachWriteTarget(target.expression, visit);
  } else if (ts.isArrayLiteralExpression(target)) {
    for (const element of target.elements) forEachWriteTarget(element, visit);
  } else if (ts.isObjectLiteralExpression(target)) {
    for (const property of target.properties) {
      if (ts.isPropertyAssignment(property)) forEachWriteTarget(property.initializer, visit);
      if (ts.isShorthandPropertyAssignment(property)) visit(property.name);
      if (ts.isSpreadAssignment(property)) forEachWriteTarget(property.expression, visit);
    }
  } else if (ts.isSpreadElement(target)) {
    forEachWriteTarget(target.expression, visit);
  } else if (ts.isAssignmentExpression(target, true)) {
    // A destructuring default only writes its left-hand target.
    forEachWriteTarget(target.left, visit);
  }
}

function localBindings(nodes) {
  const scopes = new Map();
  function bind(scope, name, declaration, value, mutable = false) {
    if (!name || !scope) return;
    if (!ts.isIdentifier(name)) {
      if (ts.isObjectBindingPattern(name) || ts.isArrayBindingPattern(name)) {
        for (const element of name.elements) {
          if (ts.isBindingElement(element)) bind(scope, element.name, declaration, undefined);
        }
      }
      return;
    }
    if (!scopes.has(scope)) scopes.set(scope, new Map());
    const table = scopes.get(scope);
    table.set(name.text, table.has(name.text) ? {} : { declaration, value, mutable });
  }
  for (const node of nodes) {
    if (ts.isVariableDeclaration(node)) {
      const flags = node.parent.flags;
      const constant = !!(flags & ts.NodeFlags.Const);
      const isVar = ts.isVariableDeclarationList(node.parent) && !(flags & ts.NodeFlags.BlockScoped);
      bind(lexicalScope(node.parent, isVar), node.name, node, constant ? functionValue(node.initializer) : undefined);
    } else if (ts.isFunctionDeclaration(node)) {
      bind(lexicalScope(node.parent), node.name, node, node, true);
    } else if (ts.isFunctionExpression(node) || ts.isParameter(node)) {
      bind(ts.isFunctionExpression(node) ? node : lexicalScope(node.parent), node.name, node);
    } else if (ts.isClassDeclaration(node) || ts.isEnumDeclaration(node) || ts.isModuleDeclaration(node)
               || ts.isImportClause(node) || ts.isImportSpecifier(node) || ts.isNamespaceImport(node)
               || ts.isImportEqualsDeclaration(node)) {
      bind(lexicalScope(node.parent), node.name, node);
    }
  }
  function resolve(node, name) {
    for (let current = node; current; current = current.parent) {
      const binding = scopes.get(current)?.get(name);
      if (binding) return binding;
    }
    return undefined;
  }
  function invalidate(target) {
    const binding = resolve(target, target.text);
    if (binding) binding.value = undefined;
  }
  // A write anywhere in the binding's scope precludes a static handler
  // inference. Reads, property assignments and writes to other bindings do not.
  for (const node of nodes) {
    if (ts.isAssignmentExpression(node)) {
      forEachWriteTarget(node.left, invalidate);
    } else if ((ts.isPrefixUnaryExpression(node) || ts.isPostfixUnaryExpression(node))
        && (node.operator === ts.SyntaxKind.PlusPlusToken || node.operator === ts.SyntaxKind.MinusMinusToken)) {
      forEachWriteTarget(node.operand, invalidate);
    } else if ((ts.isForInStatement(node) || ts.isForOfStatement(node))
        && !ts.isVariableDeclarationList(node.initializer)) {
      forEachWriteTarget(node.initializer, invalidate);
    }
  }
  return resolve;
}

function syntaxSignals(nodes, source, text) {
  const signals = new Map();
  const markers = new Map();
  const key = (start, end) => start + ":" + end;
  function add(start, end) {
    signals.set(key(start, end), [start, end]);
    if (signals.size > MAX_RECORDS) throw new ParseLimit();
  }
  function comment(start, end) {
    add(start, end);
    if (/^(?:\/\/\s*specguard:sample\s*|\/\*[ \t]*specguard:sample[ \t]*\*\/)$/.test(text.slice(start, end))) {
      const row = source.getLineAndCharacterOfPosition(start).line;
      if (!markers.has(row)) markers.set(row, []);
      markers.get(row).push([start, end]);
    }
  }
  const comments = new Set();
  function addComment(start, end) {
    const id = key(start, end);
    if (!comments.has(id)) {
      comments.add(id);
      comment(start, end);
    }
  }
  const visited = new Set();
  function scanTrivia(position) {
    if (visited.has(position)) return;
    visited.add(position);
    ts.forEachLeadingCommentRange(text, position, addComment);
    ts.forEachTrailingCommentRange(text, position, addComment);
  }
  // Use concrete syntax tokens so trivia near punctuation (including JSX
  // braces) is considered without treating regex literals as comments.
  const pending = [source];
  let count = 0;
  while (pending.length) {
    const node = pending.pop();
    if (++count > 4 * MAX_NODES) throw new ParseLimit();
    if (ts.isJSDoc(node) || ts.isJsxText(node)) continue;
    const children = node.getChildren(source);
    if (!children.length) scanTrivia(node.pos);
    for (const child of children) pending.push(child);
  }
  for (const node of nodes) {
    if (ts.isStringLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node)
        || ts.isTemplateHead(node) || ts.isTemplateMiddle(node) || ts.isTemplateTail(node) || ts.isJsxText(node)) {
      add(node.getStart(source), node.end);
    }
  }
  return { signals: [...signals.values()], markers };
}

function validJavaScript(extension, text) {
  const sourceType = javascriptModes.get(extension);
  if (!sourceType) return true;
  try {
    parseJavaScript(text, {
      sourceType,
      plugins: extension === ".js" || extension === ".jsx" ? ["jsx"] : [],
      attachComment: false,
    });
    return true;
  } catch (error) {
    if (error instanceof SyntaxError) return false;
    throw error;
  }
}

function inventory(path, text) {
  const extension = path.slice(path.lastIndexOf(".")).toLowerCase();
  const source = ts.createSourceFile("snapshot" + extension, text, ts.ScriptTarget.Latest, true, kinds[extension]);
  if (source.parseDiagnostics.length) return { notice: "malformed-syntax" };
  const nodes = syntaxNodes(source);
  if (!validJavaScript(extension, text)) return { notice: "malformed-syntax" };
  const resolve = localBindings(nodes);
  const { signals, markers } = syntaxSignals(nodes, source, text);
  const artifacts = [];
  const findings = [];
  const routes = new Set();
  const reactOwners = new Set();
  const location = (node) => [node.getStart(source), node.end];
  const add = (node, kind, name, method = null) => {
    if (name.length > MAX_LABEL_LENGTH || artifacts.length >= MAX_RECORDS) throw new ParseLimit();
    artifacts.push([kind, name, method, null, ...location(node)]);
  };
  const finding = (node, rule) => findings.push([rule, ...location(node)]);
  const isAppPage = /^(?:src\/)?app\/(?:.*\/)?page\.(?:tsx?|jsx?)$/.test(path);
  const isPagesPage = /^(?:src\/)?pages\/(?!api\/|_(?:app|document|error)\.)(?:.*\/)?[^/]+\.(?:tsx?|jsx?)$/.test(path);
  const isAppRoute = /^(?:src\/)?app\/(?:.*\/)?route\.(?:tsx?|jsx?)$/.test(path);
  const isPagesRoute = /^(?:src\/)?pages\/api\/(?:.*\/)?[^/]+\.(?:tsx?|jsx?)$/.test(path);
  const isTestFile = /(?:^|\/)(?:__tests__|tests)\/|\.(?:test|spec)\.[^.]+$/.test(path);
  const packageOf = (node) => node?.moduleSpecifier && ts.isStringLiteral(node.moduleSpecifier)
    ? node.moduleSpecifier.text : "";
  const hasUnsupportedImport = (node) => {
    if (ts.isImportDeclaration(node) || ts.isExportDeclaration(node)) {
      return otherFrameworks.has(packageOf(node));
    }
    if (!ts.isCallExpression(node) || node.arguments.length !== 1) return false;
    const callee = node.expression;
    const name = node.arguments[0];
    return ts.isIdentifier(callee) && callee.text === "require"
      && ts.isStringLiteralLike(name) && otherFrameworks.has(name.text)
      && !resolve(callee, callee.text);
  };
  const outside = nodes.some(hasUnsupportedImport);

  for (const node of source.statements) {
    if (ts.isFunctionDeclaration(node)) {
      if (node.name) add(node, "js-function", node.name.text);
      if (hasModifier(node, ts.SyntaxKind.DefaultKeyword)) {
        if (isAppPage || isPagesPage) add(node, isAppPage ? "next-app-page" : "next-pages-page", "default");
        if (isPagesRoute && node.body) {
          add(node, "next-pages-route", "default");
          routes.add(node);
        }
      }
      if (isAppRoute && node.name && node.body && methods.has(node.name.text)
          && hasModifier(node, ts.SyntaxKind.ExportKeyword) && !hasModifier(node, ts.SyntaxKind.DefaultKeyword)) {
        add(node, "next-app-route", node.name.text, node.name.text);
        routes.add(node);
      }
    } else if (ts.isVariableStatement(node)) {
      for (const declaration of node.declarationList.declarations) {
        if (!ts.isIdentifier(declaration.name)) continue;
        add(declaration, "js-variable", declaration.name.text);
        const callback = functionValue(declaration.initializer);
        if (isAppRoute && callback && methods.has(declaration.name.text)
            && hasModifier(node, ts.SyntaxKind.ExportKeyword)) {
          add(declaration, "next-app-route", declaration.name.text, declaration.name.text);
          routes.add(callback);
        }
      }
    } else if (ts.isClassDeclaration(node) && node.name) {
      add(node, "js-class", node.name.text);
      if ((isAppPage || isPagesPage) && hasModifier(node, ts.SyntaxKind.DefaultKeyword)) {
        add(node, isAppPage ? "next-app-page" : "next-pages-page", "default");
      }
    } else if (ts.isExportAssignment(node) && !node.isExportEquals) {
      const expression = node.expression;
      const binding = ts.isIdentifier(expression) ? resolve(expression, expression.text) : undefined;
      const callback = binding?.value ?? functionValue(expression);
      const componentClass = ts.isClassExpression(expression)
        || (binding?.declaration && ts.isClassDeclaration(binding.declaration));
      const target = binding?.declaration ?? expression;
      if ((isAppPage || isPagesPage) && (callback || componentClass)) {
        add(target, isAppPage ? "next-app-page" : "next-pages-page", "default");
      }
      if (isPagesRoute && callback) {
        add(target, "next-pages-route", "default");
        routes.add(callback);
      }
    }
  }

  function owner(node) {
    for (let current = node.parent; current !== source; current = current.parent) {
      if (ts.isFunctionLike(current)) return current;
    }
    return undefined;
  }
  function jsx(node) {
    const component = owner(node);
    if (!component) return;
    const parent = component.parent;
    const name = component.name ?? (ts.isVariableDeclaration(parent) ? parent.name : undefined);
    const isDefault = ts.isExportAssignment(parent) || hasModifier(component, ts.SyntaxKind.DefaultKeyword);
    if (!isDefault && !(name && ts.isIdentifier(name) && /^[A-Z]/.test(name.text))) return;
    if (!reactOwners.has(component)) {
      reactOwners.add(component);
      add(component, "react-component", name?.text ?? "default");
    }
    if (ts.isJsxFragment(node) || !ts.isIdentifier(node.tagName) || !controls.has(node.tagName.text)) return;
    // A later attribute or spread can override an earlier explicit handler.
    const used = new Set();
    for (let index = node.attributes.properties.length - 1; index >= 0; index--) {
      const attr = node.attributes.properties[index];
      if (ts.isJsxSpreadAttribute(attr)) break;
      if (!ts.isJsxAttribute(attr) || !ts.isIdentifier(attr.name) || !events.has(attr.name.text)
          || used.has(attr.name.text)) continue;
      used.add(attr.name.text);
      if (!attr.initializer || !ts.isJsxExpression(attr.initializer) || !attr.initializer.expression) continue;
      let handler = attr.initializer.expression;
      while (ts.isParenthesizedExpression(handler)) handler = handler.expression;
      let callback = functionValue(handler);
      if (ts.isIdentifier(handler)) {
        const binding = resolve(handler, handler.text);
        if (binding?.value && (binding.mutable || binding.declaration.end <= handler.pos)) callback = binding.value;
      }
      if (callback?.body) add(callback, "react-handler", attr.name.text);
      if (callback?.body && ts.isBlock(callback.body) && callback.body.statements.length === 0) {
        // Use the body declaration location, including for a referenced callback.
        finding(callback, "react-empty-handler");
      }
    }
  }
  function namedTest(node) {
    if (!ts.isIdentifier(node.expression) || node.arguments.length < 2
        || !ts.isStringLiteralLike(node.arguments[0]) || !functionValue(node.arguments[1])) return;
    const name = node.expression.text;
    const declaration = resolve(node.expression, name)?.declaration;
    if (declaration) {
      if (!ts.isImportSpecifier(declaration) || !["test", "it"].includes((declaration.propertyName ?? declaration.name).text)
          || !testPackages.has(packageOf(declaration.parent.parent.parent))) return;
    } else if (!isTestFile || !["test", "it"].includes(name)) {
      return;
    }
    add(node, "js-test", node.arguments[0].text);
  }
  function marked(node) {
    const [start, end] = location(node);
    const first = source.getLineAndCharacterOfPosition(start).line;
    const last = source.getLineAndCharacterOfPosition(end).line;
    const lines = source.getLineStarts();
    return (markers.get(first - 1) ?? []).some(([begin, finish]) =>
      !text.slice(lines[first - 1], begin).trim() && !text.slice(finish, start).trim())
      || (markers.get(last) ?? []).some(([begin]) => begin >= end && !text.slice(end, begin).trim());
  }
  for (const node of nodes) {
    if (ts.isJsxOpeningElement(node) || ts.isJsxSelfClosingElement(node) || ts.isJsxFragment(node)) jsx(node);
    if (ts.isCallExpression(node)) namedTest(node);
    if (ts.isReturnStatement(node) && routes.has(owner(node)) && marked(node) && literal(node.expression)) {
      finding(node, "sample-literal-response");
    }
  }
  if (findings.length + artifacts.length + signals.length > MAX_RECORDS) throw new ParseLimit();
  const bytes = new Uint32Array(text.length + 1);
  for (let i = 0; i < text.length;) {
    const code = text.codePointAt(i);
    const width = code > 0xffff ? 2 : 1;
    bytes[i + width] = bytes[i] + (code < 0x80 ? 1 : code < 0x800 ? 2 : width === 2 ? 4 : 3);
    i += width;
  }
  const withBytes = (record) => [...record.slice(0, -2), bytes[record.at(-2)], bytes[record.at(-1)]];
  return { artifacts: artifacts.map(withBytes), findings: findings.map(withBytes),
    signals: signals.map(withBytes), outside, test_file: isTestFile };
}

const input = readline.createInterface({ input: process.stdin, crlfDelay: Infinity, terminal: false });
(async () => {
  for await (const line of input) {
    const [path, text] = JSON.parse(line);
    let data;
    try {
      data = inventory(path, text);
    } catch (error) {
      if (!(error instanceof ParseLimit || error instanceof RangeError)) throw error;
      data = { fatal: "parser-resource-limit" };
    }
    if (!process.stdout.write(JSON.stringify(data) + "\n")) {
      await new Promise((resolve) => process.stdout.once("drain", resolve));
    }
  }
})().catch(() => { process.exitCode = 1; });
