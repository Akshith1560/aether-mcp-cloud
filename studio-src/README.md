Edit `studio-src/app.ts` and rebuild the static browser asset from the repository root with

    npx --yes --package typescript@4.9.5 tsc -p studio-src

Commit the emitted app.js alongside source changes. The public page runs without a compiler or a network dependency.
