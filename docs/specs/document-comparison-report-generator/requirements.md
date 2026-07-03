# Requirements Document

## Introduction

This document defines the requirements for the "Document Comparison Report Generator" — a tool that accepts multiple articles or documents as input, uses the Claude API (Anthropic) to analyze common points, differences, and key takeaways across all inputs, and automatically generates a structured report in Markdown format.

The tool is implemented in Python and runs on a serverless architecture using AWS Lambda + API Gateway. It is designed to be published as a GitHub portfolio project, with careful attention to security, cost management, and maintainability.

---

## Glossary

- **System**: The Document Comparison Report Generator as a whole
- **API**: The HTTP endpoint exposed by AWS API Gateway
- **Analyzer**: The component that calls the Claude API to analyze documents
- **ReportGenerator**: The component that formats analysis results into a Markdown report
- **InputValidator**: The component that validates the format, size, and count of input data
- **Document**: A unit of text content — either plain text or text extracted from a PDF — submitted by the user
- **Report**: A Markdown string produced by the ReportGenerator from the Analyzer's output
- **CredentialManager**: The component that reads API keys and AWS credentials from environment variables
- **Claude_API**: The text generation API provided by Anthropic's Claude models

---

## Requirements

### Requirement 1: Document Input Acceptance

**User Story:** As an analyst, I want to submit multiple texts, articles, or PDFs together, so that I can request a comparative analysis without manual copy-and-paste.

#### Acceptance Criteria

1. THE System SHALL accept HTTP POST requests containing 2 or more Documents via the API endpoint.
2. WHEN a request contains fewer than 2 Documents, THE InputValidator SHALL return an HTTP 400 response with an error message specifying the minimum count requirement.
3. WHEN a request contains more than 10 Documents, THE InputValidator SHALL return an HTTP 400 response with an error message specifying the maximum count of 10.
4. WHEN a Document is submitted as a PDF file, THE System SHALL extract the text content from the PDF before passing it to the Analyzer.
5. WHEN a PDF file yields fewer than 1 non-whitespace character after text extraction (e.g., a scanned image-only PDF), THE InputValidator SHALL return an HTTP 422 response with an error message indicating the file is not processable.
6. WHEN the total size of all Documents in a single request exceeds 10 MB, THE InputValidator SHALL return an HTTP 413 response with an error message specifying the size limit.
7. THE InputValidator SHALL accept Documents in plain text (UTF-8) and PDF formats; all other MIME types SHALL be rejected with an HTTP 415 response.
8. WHEN a plain text Document is submitted with an encoding other than UTF-8, THE InputValidator SHALL return an HTTP 400 response with an error message indicating the required encoding.
9. WHEN any single Document exceeds 5 MB in size, THE InputValidator SHALL return an HTTP 413 response with an error message specifying the per-file size limit.
10. WHEN the combined extracted text of all Documents in a single request exceeds 400,000 characters, THE InputValidator SHALL return an HTTP 413 response with an error message specifying the character count limit. (Added to prevent requests that pass the byte-size check in 1.6 but would still exceed the Claude_API's context window, guaranteeing failure downstream. See design.md ADR-2.)

---

### Requirement 2: Document Comparison and Analysis

**User Story:** As an analyst, I want the common points, differences, and key takeaways of multiple documents to be automatically organized, so that I can save the time spent reading and comparing them manually.

#### Acceptance Criteria

1. WHEN the InputValidator accepts a valid request containing between 2 and 10 Documents, THE Analyzer SHALL send all Documents to the Claude_API in a single prompt to extract common points, differences, and key points across all Documents.
2. THE Analyzer SHALL read the Claude model name from an environment variable named `CLAUDE_MODEL_NAME`, so that the model can be switched without modifying source code.
3. WHERE `CLAUDE_MODEL_NAME` is not set, THE Analyzer SHALL use `claude-3-5-sonnet-20241022` as the default model name.
4. WHEN the Claude_API returns a successful response, THE Analyzer SHALL pass the response text to the ReportGenerator.
5. WHEN the Claude_API returns any non-2xx HTTP status code, THE Analyzer SHALL return an HTTP 502 response with an error message that includes the Claude_API error code.
6. WHEN the Claude_API does not respond within 25 seconds, THE Analyzer SHALL return an HTTP 504 response with a timeout error message. (Revised from 60 seconds: the API Gateway HTTP API integration timeout is a fixed 30-second platform limit, making a 60-second downstream call physically unreachable in a synchronous request/response design. See design.md ADR-1.)
7. THE Analyzer SHALL instruct the Claude_API to structure the analysis into three sections: (1) Common Points, (2) Differences, and (3) Key Takeaways.
8. WHEN any submitted Document contains no non-whitespace characters, THE InputValidator SHALL return an HTTP 400 response with an error message identifying the empty Document.
9. WHEN the Claude_API returns a successful response but the response body is empty or cannot be parsed as text, THE Analyzer SHALL return an HTTP 502 response with an error message indicating an unparseable response from the Claude_API.
10. WHEN the Claude_API returns a retryable error (HTTP 429 or a 5xx status), THE Analyzer SHALL retry the request at most once with backoff, provided sufficient time remains within the request's internal deadline; otherwise it SHALL return an HTTP 502 response without retrying.

---

### Requirement 3: Report Generation and Return

**User Story:** As an analyst, I want to receive analysis results as a Markdown-formatted report, so that I can paste it directly into documents or blog posts.

#### Acceptance Criteria

1. WHEN the Analyzer passes analysis results to the ReportGenerator, THE ReportGenerator SHALL produce a Report in Markdown format in which each of the three sections — Common Points, Differences, and Key Takeaways — is rendered as a level-2 Markdown heading (`##`).
2. THE ReportGenerator SHALL include a metadata block at the top of the Report, formatted as a fenced code block, containing `generated_at` (ISO 8601 timestamp) and `document_count` (integer count of Documents analyzed).
3. WHEN the Report is generated successfully, THE API SHALL return an HTTP 200 response with a JSON body containing the Report as a string field named `report`.
4. THE ReportGenerator SHALL ensure that all topics, claims, and conclusions present in the Analyzer output appear in the Report without omission.
5. IF the Analyzer passes empty or null output to the ReportGenerator, THEN THE System SHALL return an HTTP 500 response with an error message indicating report generation failure.

---

### Requirement 4: Secure Credential Management

**User Story:** As a developer, I want to manage API keys and credentials without hardcoding them, so that no credentials are leaked when the project is published on GitHub.

#### Acceptance Criteria

1. THE CredentialManager SHALL read the Anthropic API key exclusively from an environment variable named `ANTHROPIC_API_KEY`.
2. THE CredentialManager SHALL read AWS credentials exclusively from environment variables (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION`) or from the AWS Lambda execution role, and SHALL NOT accept credentials from any other source.
3. IF the `ANTHROPIC_API_KEY` environment variable is not set at startup, before processing any request, THEN THE System SHALL terminate initialization and emit an ERROR-level log message stating the missing variable name — without including any credential value in the log output.
4. IF any required AWS credential environment variable is not set and no Lambda execution role is available at startup, THEN THE System SHALL terminate initialization and emit an ERROR-level log message stating the missing variable name — without including any credential value in the log output.
5. THE System's source code repository SHALL include a `.gitignore` file that contains explicit entries for `.env`, `*.pem`, `*.key`, and `*credentials*`, so that a static check of the `.gitignore` file can confirm their presence.
6. THE System SHALL NOT write the value of `ANTHROPIC_API_KEY` or any AWS credential to any stdout, stderr, log file, or HTTP response body under any circumstances, including error scenarios.

---

### Requirement 5: AWS Serverless Architecture and Cost Management

**User Story:** As a developer, I want the system to run on a serverless AWS architecture with awareness of the free tier, so that I can achieve a low-cost, scalable setup for portfolio use.

#### Acceptance Criteria

1. THE System SHALL run on AWS Lambda with a memory allocation of 512 MB or less per invocation, to remain within free-tier usage for low-traffic portfolio use.
2. THE System SHALL expose the Lambda function via AWS API Gateway (HTTP API type) to minimize per-request costs compared to the REST API type.
3. THE System SHALL configure the Lambda function's timeout to 29 seconds, remaining under the API Gateway HTTP API's fixed 30-second integration timeout so that a platform-level cutoff never occurs before the function can respond. THE System SHALL monitor its own remaining execution time during request processing and, upon reaching an internal deadline of 28 seconds, SHALL proactively return an HTTP 504 response whose body includes the `request_id` and a message indicating a timeout — rather than relying on the platform to terminate the invocation, which would prevent any response body from being returned. (Revised from "exceeds 30 seconds": a hard platform-triggered timeout cannot produce a response body, making the original criterion unimplementable. See design.md ADR-1.)
4. THE System SHALL store no persistent data in AWS services such as DynamoDB or S3 by default, so that storage costs are not incurred for standard usage.
5. WHERE logging is required, THE System SHALL write logs to AWS CloudWatch Logs with a log retention period of 7 days, so that log storage volume remains within free-tier limits.
6. THE System's deployment configuration SHALL be defined in a single infrastructure-as-code file (e.g., AWS SAM template or Terraform) that enables the entire stack to be deployed with one CLI command and destroyed with one CLI command.

---

### Requirement 6: Error Handling and Observability

**User Story:** As a developer, I want to quickly identify the cause of errors when they occur, so that I can demonstrate high operational quality in my portfolio.

#### Acceptance Criteria

1. WHEN an unhandled exception occurs within any component, THE System SHALL catch the exception, log the full stack trace to CloudWatch Logs, and return an HTTP 500 response with a generic error message that does not include stack traces, file paths, or internal variable names, but does include the `request_id`.
2. THE System SHALL assign a unique UUID v4 `request_id` to each incoming request and include it in all log entries and error response bodies related to that request, so that end-to-end tracing is possible.
3. WHEN a request completes successfully, THE System SHALL log an INFO-level entry containing the `request_id`, number of Documents processed, and total processing time in milliseconds.
4. WHEN a request fails, THE System SHALL log an ERROR-level entry containing the `request_id`, the component where the failure occurred, and an error category from the following enumeration: `VALIDATION_ERROR`, `CLAUDE_API_ERROR`, `TIMEOUT_ERROR`, `INTERNAL_ERROR`.
5. WHEN a request lifecycle ends — whether by success or failure — THE System SHALL ensure exactly one INFO or ERROR log entry is emitted for that request, containing the `request_id` and the final outcome.
