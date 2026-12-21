# Employee import specification

HR staff need to load up to 50,000 employees at a time, see progress, repair bad records using source line numbers and browse the resulting directory.

## Decisions

- Require UTF-8, optionally with a BOM, and the exact nine-column header from the fixtures. A strict contract prevents columns from being silently mapped to the wrong fields. An empty file, header-only file, invalid encoding, malformed quoting or a NUL byte fails the file before inserts.
- Count records separately from physical lines. The header occupies line 1. A quoted multiline record is reported at its starting line. Blank records and incorrect column counts are rejected individually so subsequent rows can still load.
- Trim surrounding whitespace. Every field except email must contain text. Validate Gregorian dates in DD-MM-YYYY, uppercase F or M and exactly ten ASCII digits for mobile. Store mobile as text to preserve leading zeros. Email has no format or uniqueness rule. Date ranges and chronological checks need additional business rules.
- Match trimmed, case-folded first and last names together with canonical DOB and mobile. Email may be missing or shared. An exact match on these four fields could merge namesakes sharing a phone and birthday. A spelling change, different Unicode representation, new mobile or corrected DOB can produce a second identity.
- The first valid occurrence wins within a file. The first committed insert wins across simultaneous files. Invalid rows reserve no identity. Repeating a valid identity leaves existing details unchanged, including email and designation. This allows safe retries. Duplicates are counted separately from validation failures and omitted from the error report.
- Accepted means valid, including duplicates. Processed equals inserted plus duplicate plus rejected. Files commit in batches so progress remains visible. An interrupted job can leave committed rows. Re-upload the full file to continue.
- Bound each record to 32 columns and 8,192 total field characters. Exceeding either limit fails the file to bound resource usage. Error downloads include extra cells joined with a vertical bar. Spreadsheet formula prefixes receive an apostrophe for safer opening.

## Scope

One local operator, one application process, a persistent database and a browser. Authentication, tenant isolation, editing, deletion, identity reconciliation, malware scanning, distributed workers, cancellation, audit screens and production deployment are outside this implementation.
