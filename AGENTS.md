# AGENTS.md

See [docs/README.md](docs/README.md) for development documentation on project design, terminology, game formats and asset organization.
Consult the documentation relevant to the task.

Read [Context.md](docs/dev/en/Context.md) before making design decisions.

Follow [CONTRIBUTING.md](CONTRIBUTING.md).

## Development

Use the [ponytail](https://github.com/DietrichGebert/ponytail) skill for coding tasks.

## Testing

Assess the need for tests based on affected behavior, regression risk and existing coverage.

When adding or modifying tests, focus on meaningful, observable behavior rather than implementation details or coverage alone. Derive expected results from specifications, established data properties or independently verified examples, not from the implementation under test. Use representative inputs and verify relevant results. Prefer real components and available fixtures over mocks. Game-format fixture generators are private and must not be added to the repository. Keep tests simple and focused. Avoid redundant cases and unnecessary test infrastructure. Do not weaken checks or update expected results merely to make tests pass. Follow existing test organization and prefer extending existing tests and modules over introducing new ones.
