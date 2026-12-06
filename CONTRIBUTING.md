# Contributing

Thank you for helping to improve the WFDB specification. Please use
[discussions](https://github.com/wfdb/wfdb-spec/discussions) for
questions and new ideas, and
[issues](https://github.com/wfdb/wfdb-spec/issues) for specific
problems and accepted proposals. The process for reviewing and
releasing changes to the specification is being discussed in
[#27](https://github.com/wfdb/wfdb-spec/issues/27).

## Checks

Every pull request is checked automatically. You can run the same
checks before opening one, from the root of the repository.

Formatting, with [Prettier](https://prettier.io) (requires
[Node.js](https://nodejs.org)):

```sh
npx prettier@3.3.3 --write .
```

Links within the repository, including links to sections, with
[lychee](https://lychee.cli.rs) (requires
[Docker](https://www.docker.com), or lychee installed locally):

```sh
docker run --rm -v "$PWD":/input:ro -w /input lycheeverse/lychee:0.24.2 \
  --offline --include-fragments '**/*.md'
```

The [test records](./tests/README.md) are written by a script. After
changing it, write them again with:

```sh
python3 tests/generate.py
```

To add a WFDB implementation to
[IMPLEMENTATIONS.md](./IMPLEMENTATIONS.md), see
[Adapters](./tests/adapters/README.md).

Links to other sites are checked once a week instead, since other
sites can be unavailable for short periods. To check them yourself,
leave out `--offline`.
