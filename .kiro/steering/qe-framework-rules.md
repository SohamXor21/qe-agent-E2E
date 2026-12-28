---
inclusion: always
---
# QE framework rules (edit to match the client framework)

- Follow AGENTS.md in the project root.
- Test stack: Playwright (Java) + Cucumber + JUnit/TestNG runner, built with Maven.
- Add project-specific conventions here once the Framework Analysis agent has run, e.g.:
  - Base package: `com.client.qe`
  - Page objects extend `BasePage` and receive `Page` via constructor
  - Test data comes from `src/test/resources/testdata/*.json`
