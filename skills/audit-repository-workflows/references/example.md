# Sample workflow

A made-up workflow with common mistakes, for showing the audit when the user has nothing to check yet.

```yaml
name: Test pull requests
on: pull_request_target
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha }}
      - run: npm ci && npm test
        env:
          DEPLOY_TOKEN: ${{ secrets.DEPLOY_TOKEN }}
```

The main problem: anyone can open a pull request, and this workflow runs their code in a job that holds a secret. The author can change `package.json` so that `npm ci` sends the token away. The safer version uses `on: pull_request`, sets `permissions: contents: read`, and gives the job no secret.
