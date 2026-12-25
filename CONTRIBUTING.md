# Contributing

## Development Process

The project's development direction is determined by its overall concept and current priorities.

### Proposing Changes

For new functionality, significant changes to existing behaviour and architectural proposals, start a discussion in an issue before implementation.

Early discussion helps establish the purpose and practical value of a change, clarify requirements and agree on its expected behaviour. It also provides an opportunity to consider the implementation approach and its place in the existing architecture.

Once the proposal is agreed upon, implementation can be handled either by the project maintainer or by the contributor.

This process helps keep development aligned with the project's direction and ensures that the scope and expectations of a change are understood before work begins.

## Development Guidelines

### Code Standards

Code is read far more often than it is written. Each component should have a single, clear responsibility and perform it well. Simplicity is preferred over cleverness. Performance is a default consideration.

- Follow the existing code style and format with `ruff`.
- Add type annotations to all function parameters.
- Remove debugging code and temporary development artifacts.
- Keep components specialised and responsibilities clearly defined.

### Documentation

Keep documentation up to date when changes affect documented functionality or technical information.

Refer to [Project Navigation](docs/README.md) to understand the purpose and scope of each documentation set.

### Testing

The project uses `pytest` for automated tests. Tests cover the library, application and development tools.

Run the test suite from the repository root:

```bash
uv run --group dev --extra gui pytest --cov=scfile --cov=tools --cov-report=term-missing
```

### Development Tools

The project provides dedicated tools for inspecting, processing and validating game assets. These tools support development workflows and help verify changes against real game data.

In particular, `Audit` checks whether game assets can be successfully decoded. This helps detect decoding failures across real resources that may not be covered by individual tests.

See [Development Tools](tools/README.md) for usage instructions and available options.

## Pull Requests

Pull requests are used to submit completed changes for review.

Describe the purpose of the change, its scope and relevant implementation details. Link the related issue when applicable.

Make sure the changes are ready for review and that relevant tests and validation have been performed.

### Code Review

Submitted changes are reviewed for correctness, consistency with the project architecture and compatibility with existing functionality.

Review discussions may involve implementation details, alternative approaches and additional changes needed before acceptance.

## Out of Scope

Reverse conversion from standard formats back to game formats will not be accepted, regardless of implementation quality.

The project is intentionally unidirectional by design.
