# Private Identity Autofill Workflow

Use this reference when a task needs local private identity information and a downstream target should be filled.

## 1. Establish The Vault Boundary

Ask which local private files should be used, or use files the user explicitly provided. If `YINTIAN_VAULT_DIR` is set, read private materials only from that directory.

Do not browse unrelated folders looking for identity documents. The vault boundary exists to avoid accidental file-system wandering.

Do not provide private source text, OCR text, ID numbers, bank card numbers, addresses, or full identity packets to remote LLMs or online AI services. The point of this workflow is to keep sensitive identity material out of remote model context.

## 2. Identify Target Requirements

Before extracting everything, understand what the target needs:

- Website: inspect the page with browser tooling.
- Word/document: use a document skill/tool to inspect fields or labels.
- PDF: use a PDF skill/tool to inspect fillable fields, labels, or visible blanks.
- Spreadsheet: use spreadsheet tooling to inspect columns/cells/labels.
- Other app: inspect with the tool appropriate to that app.

The goal is a list of required and optional identity fields. If target inspection is impossible, infer a tentative list and mark it as unverified.

## 3. Extract Local Identity Data

Use `scripts/source_extract.py`:

```bash
python yintian-skill/scripts/source_extract.py /path/to/id-card.txt /path/to/document.pdf
```

For images, scans, and screenshots, the extractor calls local OCR through `scripts/ocr_engine.py`, which uses RapidOCR + OpenVINO local inference.

Then build the identity packet:

```bash
python yintian-skill/scripts/identity_extract.py /path/to/id-card.txt --out /tmp/private-packet.json
```

The packet should contain candidates, evidence, source paths, and derived values. Keep multiple candidates when documents disagree.

## 4. Create The Target Mapping

Map target field names to identity packet fields:

- Map by meaning, not only by exact label.
- Keep source evidence for each selected value.
- Prefer direct evidence over derived values when both are available.
- Mark missing fields instead of inventing values.
- Mark conflicts and OCR uncertainty for confirmation.

Use this shape internally or in the final report when useful:

```json
{
  "target_field": "身份证号",
  "identity_field": "id_number",
  "value": "110105198503071234",
  "source": "/vault/id-card.txt",
  "status": "ready"
}
```

## 5. Handoff To Downstream Capability

This skill does not write into the target. Use the appropriate capability:

- Website target: browser tools.
- Word target: Word/document skill.
- PDF target: PDF skill.
- Spreadsheet target: spreadsheet/xlsx skill.
- Unknown target: choose a tool based on the target file/app.

Pass only the fields needed by the target where practical. Do not expose the full packet when a small subset is enough.

If a downstream capability would require sending sensitive identity fields to a remote model, stop and ask the user before proceeding. Prefer local/browser/document/PDF/spreadsheet tools that can write the target without using a remote LLM for the sensitive content.

## 6. Acceptance Check

Do a final check after the downstream fill attempt.

Prefer readback verification:

- Re-read the website/document/PDF/spreadsheet when the downstream tool supports it.
- Compare the target's filled values with the selected mapping.
- Flag fields that did not write, wrote to the wrong place, or differ from the mapped value.

If readback is not possible:

- Require a fill ledger from the downstream action: target field, value attempted, status, and error if any.
- Treat the result as not fully verified.

## 7. Report Missing And Uncertain Information

Always end with a user-facing status:

- **Filled**: values successfully written or attempted.
- **Missing user input**: required fields not found in local private materials.
- **Needs confirmation**: OCR low confidence, ambiguous mapping, derived values, or multiple candidates.
- **Conflicts**: values disagree across sources.
- **Verification status**: readback verified, ledger-only, or not verifiable.

Do not hide missing identity information. Ask the user to provide it or confirm how to proceed.
