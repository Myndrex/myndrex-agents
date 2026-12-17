# Security and privacy

Use this package inside a trusted host. It executes Python callbacks in the
current process. Register only code you control. An approved callback has the
same operating system privileges as the host.

- Authenticate the reviewer and check run access outside this library. Never use
  model output or a free-text form field as proof of identity.
- Treat arguments and model responses as untrusted. Validate business limits
  inside the tool. Keep consequential actions behind a named approval.
- Routing sends declared inputs to the configured model before any tool approval.
  Share only data the provider is allowed to process.
- Keep SQLite files outside the repository with permissions limited to the
  service. They contain original data, results and pending review arguments.
  Protect backups and define a retention period. No encryption is bundled.
- The event export excludes raw inputs, output values and error messages.
  It includes reviewer identifiers and workflow metadata. Protect exported
  files. The records are not tamper-proof against database administrators.
- Use the trusted host to provide provider clients. Never commit credentials,
  private documents, local databases or recorded provider conversations.
- Report concerns privately to the project owner using a synthetic reproducer.
  Do not include confidential data.
