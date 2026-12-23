# How the Verbatim frontend works

The application under `web/` uses Next.js App Router, TypeScript and Tailwind. It listens on port 5173 so the default FastAPI CORS setting works. Open the site at `http://localhost:5173`. See the [PowerShell setup](../README.md#quick-start) and [Stitch token inventory](DESIGN_TOKENS.md).

## What runs where

```mermaid
sequenceDiagram
  participant B as Browser
  participant N as Next.js
  participant F as FastAPI
  B->>N: GET /
  N-->>B: Landing HTML and public settings
  B->>F: POST /repos
  F-->>B: Normalized URL and chunk count
  B->>N: Navigate to /r/owner/repo
  N-->>B: Workspace server component payload
  B->>F: POST /ask
  F-->>B: Answer, sources, verification counts
  B->>B: Render Markdown and inspect a source
```

**Server rendering.** [app/layout.tsx](app/layout.tsx) opts both routes into request-time rendering. On a direct visit Next sends HTML for the requested page, including its initial form. [app/page.tsx](app/page.tsx) renders the brand, instructions and index form. [The workspace page](app/r/%5Bowner%5D/%5Brepo%5D/page.tsx) awaits the route parameters and validates the GitHub URL. An invalid path renders a 404. Next handles links and client navigation using its App Router.

**Hydration.** React attaches event handlers to the initial HTML. The stateful boundaries are [IndexForm](components/IndexForm.tsx) and [Workspace](components/Workspace.tsx). Visiting a page alone never starts indexing or spends model credits. The answer and source data arrive only after submission.

**Configuration.** [lib/options.ts](lib/options.ts) reads two server process variables and passes their public values to those components. The `VITE_` names are retained for compatibility with the requested settings. Next runs the build. `VITE_API_URL` must be reachable from the browser. The API and PostgreSQL credentials belong exclusively to the Python process. API calls go directly to FastAPI, so the browser origin must be allowed by `CORS_ORIGINS`.

## Following one request

1. [lib/labels.ts](lib/labels.ts) validates the complete GitHub URL before navigation and removes a trailing slash and `.git`. Server validation is authoritative. Example chips just fill the input.
2. [lib/api.ts](lib/api.ts) owns the request and response types, JSON POST calls and FastAPI error parsing. Both 200 and 201 resolve to an index result. The progress bar is indeterminate because the server returns only a final count.
3. The browser uses the normalized URL from the index response to navigate. It caches the count in session storage for the repo pill. A direct visit may omit the count. There is no automatic re-index on page load.
4. The workspace sends one independent question at a time with `k=5`. Enter submits, Shift+Enter inserts a newline, and composition events keep their normal behavior. Successful turns are local React state. They disappear on reload and earlier questions are not sent to the model.
5. A 404 offers to index the repository, then resubmits that question. A failed request offers retry. Each retry can make another paid call. An abstention has a separate closest-matches view.
6. [AnswerCard](components/AnswerCard.tsx) processes Markdown text nodes. It skips raw HTML, images, code and existing links when creating chips. An exact path and both inclusive endpoints must match a source in the same answer. Unmatched chips stay disabled. The verification line uses the API counts. It cannot establish the truth of a claim.
7. [SourcePanel](components/SourcePanel.tsx) shows the first match by default on desktop. Selecting a chip or context row changes the source. Below 1024px selection opens a native modal dialog with Escape support. [Code](components/Code.tsx) renders plain text immediately and loads Shiki on demand. Unsupported types keep their original text. GitHub links encode each path segment and use `HEAD`. If the repository changes, that revision may differ from the indexed checkout.

## Mock mode and testing

Set `$env:VITE_USE_MOCK='true'` in PowerShell before `npm run dev`. [lib/mock.ts](lib/mock.ts) simulates latency and supplies the Stitch example for every repository. It makes no backend request. The sample chunks are excerpts from the design, so their links do not guarantee matching files in a real repo. Ask a question containing `not found` or `unverified` to exercise the two alternate replies. Remove the setting and restart Next to return to FastAPI.

Run `npm test` for Vitest and Testing Library checks, and `npm run build` for the production compiler and TypeScript checks. To test the browser manually, index `https://github.com/octocat/Hello-World`, ask what greeting is in the README, select the citation and follow the GitHub link. Use mock mode to avoid live requests.
