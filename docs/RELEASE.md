# Integration verification

Run the Python backend workflow against PostgreSQL with pgvector and Redis.
Run the control plane tests and Lighthouse on a production build.
Require a passing edge build and a successful container smoke test before release.
Only publish images from a reviewed commit. Keep credentials and live service
configuration outside this repository. Demo responses are not evidence of
connectivity to a deployed server.
