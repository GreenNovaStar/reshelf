# reshelf web GUI

React + TypeScript + Vite front end for reshelf. It talks to the HTTP API served by `reshelf serve`.

See [docs/architecture.md](../docs/architecture.md#web-gui) for how it fits together.

```bash
npm install
npm run dev           # Vite dev server; API calls are proxied to http://127.0.0.1:8765 (run `reshelf serve`)
npm run build         # type-check and build into ../src/reshelf/web (commit the result)
npm run format        # prettier
npm run lint          # oxlint
npm test              # vitest
```

Set `RESHELF_API` to proxy to a different server during development.
