# Distribution and attribution

SpecGuard and the owner-controlled synthetic samples come from the Git source identified in the release manifest. The source has no project-wide LICENSE file at that revision. This package does not grant an additional license for those materials. Git, Node.js, CPython, PowerShell, uv and your browser are installed separately and distributed under their own terms.

- The prebuilt browser assets include Next.js 16.4.6, React 19.3.1 and React DOM 19.3.1. Their upstream license texts and Next.js bundled license and notice files are under `licenses/`. The frontend lock lists the build dependency versions.
- The Next.js browser polyfill embeds [core-js 3.38.1](https://github.com/zloirock/core-js/blob/v3.38.1/LICENSE), [whatwg-fetch 3.0.0](https://github.com/github/fetch/blob/v3.0.0/LICENSE) and [object-assign 4.1.1](https://github.com/sindresorhus/object-assign/blob/v4.1.1/license). Their complete MIT licenses and copyright notices are included at `licenses/core-js-3.38.1/LICENSE`, `licenses/whatwg-fetch-3.0.0/LICENSE` and `licenses/object-assign-4.1.1/LICENSE`.
- The remaining browser bundles include `@swc/helpers` 0.5.23 (Apache-2.0) and copies of Scheduler 0.28.0, `path-to-regexp` and the browser `process` shim (MIT). The respective upstream license files are under `licenses/@swc/helpers/` and `licenses/next/dist/compiled/{scheduler,path-to-regexp,process}/`.
- The static parser ships TypeScript 5.9.3 (Apache-2.0) and the locked Babel parser, types and helpers (MIT). The upstream licenses and applicable notices are kept in their package directories under `specguard/_static/node_modules/`.
- Python dependencies are installed from the app lock and the exact Loan lock retrieved from the approved Git bundle. Their installed package metadata retains upstream notice and license files.

The Order export fixture and Loan API are synthetic examples. Order's authored JUnit is retained by the app as fixture evidence. The Loan native JUnit is produced on the user's machine by the fixed runner.
