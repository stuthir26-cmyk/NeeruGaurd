# NeeruGuard frontend

The Member 1 frontend is a responsive, bilingual React application for community
rainwater planning and maintenance. Until the Member 2/3 API contracts are
available, it runs in clearly labeled demo mode; edits are held in React state
and are not saved to a server.

## Run locally

```sh
npm install
npm run dev
```

Use the language selector to switch between English and Kannada. The five
navigation screens cover the community overview, building profile, water plan,
maintenance tasks, and impact. The sample rainfall record is deliberately
incomplete; no full-year estimate is presented. A generic JSON request helper
is available in `src/api/client.ts` for integration once endpoint contracts are
defined.

## Checks

```sh
npm test
npm run build
```