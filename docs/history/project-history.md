# Project history

[日本語](../ja/history/project-history.md) · [Documentation](../README.md)

These milestones draw on the Git history before publication and the current documentation. They trace changes to the documents, agents, search, interface and evaluation leading up to the public version. Individual commits contain the finer details.

## Document search prototype

In July 2026, the first implementation established a baseline for retrieval and question answering. It converted PDFs, spreadsheets, presentations, notebooks and images to a common document representation and tested generating answers from search results.

The project then separated question analysis, search, table analysis, formatting checks, image inspection, calculation and document comparison into tools. The resulting agentic RAG pipeline recorded a document ID and locator for each source used in the answer. The evaluation gained a check for withholding an answer when the documents did not support it.

## Local web application

In September 2026, the project added a loopback-only FastAPI and React application. It stored questions, answers and references in SQLite and used the conversation to turn follow-ups into searchable questions.

The backend kept user document paths local. The model received application-issued document IDs and the content needed for each operation. Read-only tools prohibited arbitrary file reads, arbitrary SQL and external writes.

## Reorganizing around specifications

In October 2026, the project separated framework adapters, domain logic, retrieval, tools, persistence and serialization. It adopted Ruff, Prettier, pre-commit, feature specifications, acceptance criteria and quality gates. A new rule required the implementation, README, evaluation and data handling documentation to change together.

## Moving to public documents

The demo replaced the earlier internal documents with the Digital Agency’s Standard Guidelines for the Promotion of a Digital Society. The manifest pins the official URLs, release dates, file sizes, SHA-256 hashes and licenses. Git excludes source documents, search indexes and the conversation database.

The public version tests representative questions and cases where the assistant should withhold an answer on a fixed document set. It records questions, expected evidence, grading methods and model settings. A small test set gives limited evidence about performance on unfamiliar questions.

## Preparing for publication

The project added cross-agent review, SQL conventions, rules for API keys and dotenv files, a display of conversation context and checks on which generated files could be released. This state marks the start of the public history.

## Using this history

The public Git history begins with an initial commit containing only the files selected for release. It excludes the original repository’s history and tags.

For current details, use [feature specifications](../../specs/), [architecture](../architecture/overview.md), [operating instructions](../getting-started/quickstart.md) and [evaluation results](../project/evaluation.md).
