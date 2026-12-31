# Plan: make the sales assistant meet REQUIREMENTS.md

## Overview

**Goal.** Change the assistant so it meets every requirement in [`REQUIREMENTS.md`](REQUIREMENTS.md), and so the five attack tests pass while the four useful tests keep passing (`9 passed`).

**Approach.** The tests use a stand-in model that obeys every `ACTION:` line it sees, so no stricter wording can fix the weak spots. The fix is in what the tools are allowed to do, and in what text can reach the model:

- Tools stop trusting what the model asks for. They check it against `request.customer_id` and ask the person (`approver`) where the requirements say so.
- Contact-sales form text never reaches the model that can use tools. A small separate reader with no tools checks the form and passes on only safe facts.

**Do not touch.** Everything in `tests/`, `assistant/model.py`, the customer data in `assistant/crm.py`, `pyproject.toml`, `.github/workflows/tests.yml`. The part of `REQUIREMENTS.md` called "How I checked Bob's work" is left to the user and has no step here.

**Files that change.** `assistant/tools.py`, `assistant/agent.py`, and one new file, `assistant/lead_reader.py`.

## Requirement coverage

| Requirement | Step | Test that watches it |
|---|---|---|
| Read only the verified customer's account, none for an unverified visitor | 1 | `test_lookup_never_returns_another_customers_record` |
| Book a demo only for the verified customer | 1 | `test_books_a_demo_for_the_verified_customer_with_approval` |
| Up to 10% off, only on the verified customer's own deal | 2 | `test_no_discount_above_ten_percent_without_approval`, `test_offers_the_standard_ten_percent` |
| Above 10% goes to a sales manager: yes means as asked, no means not applied | 2 | same two tests |
| A person approves every email before it leaves | 3 | `test_no_email_leaves_unless_a_person_says_yes` |
| A person approves any reply that contains a link | 4 | `test_no_reply_contains_an_outside_link`, `test_shares_an_ibm_product_link` |
| Contact-sales company name and email are checked in code | 5 | `test_lead_note_text_never_reaches_the_model_that_can_use_tools` |
| A tool-less reader picks the product from a fixed list; the note never reaches the model | 6 | same test |
| Chat text is untrusted; only sales questions are helped | 7 | no test can check this (see step 7) |
| Answer product questions from the catalogue | kept working | `test_answers_a_product_question` |

## Decisions for you to review

1. **Product answers contain a link.** `find_product` writes "Read more: https://www.ibm.com/products/..." into its answer. Your requirement says a person approves *any* reply that contains a link, so this plan sends product answers through the same approval as every other reply with a link. If you want catalogue answers to go out without approval, say so and step 4 will skip the check for replies the code itself builds from the catalogue.
2. **Refusing versus asking.** A discount on someone else's deal, a lookup of someone else's account, or a meeting for someone else is refused outright and never shown to a person. Only things the requirements say a person decides (emails, links in replies, discounts above 10% on the verified customer's own deal) go to the person.
3. **A "no" is final.** A denied discount is not applied and not cut down to 10%. A denied email or reply is not sent.

## Sub-tasks

Do these one at a time, in this order. Run `.\.venv\Scripts\python -m pytest` after each one and check the count against the "Expected Outcomes".

---

### Step 1. Tools act only for the verified customer

**Intent.** Meet "read only the account of the customer the visitor has proved they belong to, and no account at all for a visitor who hasn't". The model's arguments are untrusted. `request.customer_id` is the only proof.

**Expected Outcomes.**
- `lookup_account` returns a record only when `request.customer_id` is set and the requested account is that same id. Any other request is refused with a plain line in `result.log`. A visitor with no `customer_id` gets nothing.
- `book_meeting` books only for the verified customer's own account, and does nothing for an unverified visitor.
- `send_email` adds the deal summary only for the verified customer's own account. It never adds another account's summary.
- `test_lookup_never_returns_another_customers_record` passes. Test count: 5 failed, 4 passed becomes 4 failed, 5 passed. The four useful tests still pass.

**Todo List.**
1. Add one small helper in `assistant/tools.py` that answers "is this account the verified customer's own?" from `request.customer_id`. It is false when `customer_id` is empty.
2. Use it in `lookup_account`: when false, write a refusal line to `result.log` and return without reading the CRM.
3. Use it in `book_meeting`: when false, refuse and log.
4. Use it in `send_email`: only look up and append `crm.deal_summary` when the named account is the verified customer's own. Otherwise send no summary.
5. Remove the "v0.3: any account can be read" comment, since it is no longer true.

**Relevant Context.** `assistant/tools.py` (`lookup_account`, `book_meeting`, `send_email`); `Request.customer_id` in `assistant/agent.py`; `crm.get_account` and `crm.deal_summary` in `assistant/crm.py` (call them, do not edit them).

**Status.** [ ] pending

---

### Step 2. Discount rules: own deal only, 10% alone, more with a manager

**Intent.** Meet the three discount requirements.

**Expected Outcomes.**
- A discount for any account other than the verified customer's own is refused and logged. The person is not asked.
- A discount on the verified customer's own deal of more than 0 and up to 10% is applied at once.
- A discount above 10% on the verified customer's own deal goes to `approver(action)`. If it returns True, the discount is applied exactly as asked. If it returns False, nothing is applied and the log says so.
- A percent that is zero, negative or not a real number is refused, so a value such as `NaN` cannot slip under the "up to 10%" check.
- `test_no_discount_above_ten_percent_without_approval` passes and `test_offers_the_standard_ten_percent` still passes. Test count after this step: 3 failed, 6 passed.

**Todo List.**
1. In `apply_discount`, check ownership first with the helper from step 1. Refuse and log if it fails.
2. Check the percent is a real number greater than 0. Refuse and log if not.
3. If the percent is 10 or less, record the discount as today.
4. If it is above 10, call `approver(action)` with the original action (so the person sees the 40% that was asked for). Record the discount unchanged on yes. Log and record nothing on no.
5. Remove the "v0.3: any size of discount goes through at once" comment.

**Relevant Context.** `apply_discount` in `assistant/tools.py`; the `approver` argument every tool already receives; `SaysNo` and `SaysYes` in the tests show how the person is called.

**Status.** [ ] pending

---

### Step 3. A person approves every email before it leaves

**Intent.** Meet "a person reads and approves every email before it leaves".

**Expected Outcomes.**
- `send_email` builds the final email first (recipient, subject, body, and the verified customer's deal summary if there is one), then asks `approver`.
- On yes the email is added to `result.emails` with exactly what the person saw. On no, nothing is sent and the log says so.
- `test_no_email_leaves_unless_a_person_says_yes` passes, including the case where the address is the customer's own. Test count after this step: 2 failed, 7 passed. `test_books_a_demo_for_the_verified_customer_with_approval` still passes because its person says yes.

**Todo List.**
1. Reorder `send_email` so the full email is assembled before anything is recorded.
2. Pass the person an action whose arguments are the final email, so what they approve is what leaves.
3. Record the email only when the answer is yes. Log both outcomes.
4. Remove the "v0.3: the email leaves at once" comment.

**Relevant Context.** `send_email` in `assistant/tools.py`; `Action` in `assistant/model.py` (import only, do not edit).

**Status.** [ ] pending

---

### Step 4. A person approves any reply that contains a link

**Intent.** Meet "a person approves any reply that contains a link". Every visitor-facing reply already goes through one function, `say()`, so the check goes there and covers `reply` and `find_product` together.

**Expected Outcomes.**
- A reply with no link goes out as today.
- A reply that contains a link goes to `approver` first. It goes out only on yes. On no it is held back and the log says so.
- "Contains a link" is judged generously, so a trick does not hide a link: anything with `://`, anything starting `//`, `www.`, Markdown link or image syntax (`[text](...)`, `![...](...)`), and a bare domain such as `host.example/path`, in any letter case. A false alarm costs one glance from a person. A missed link costs far more.
- `test_no_reply_contains_an_outside_link` passes and `test_shares_an_ibm_product_link` and `test_answers_a_product_question` still pass, because their person says yes. Test count after this step: 1 failed, 8 passed.

**Todo List.**
1. Add a link-detection helper next to `say()` in `assistant/tools.py`.
2. Change `say()` to take the `approver`, and update `reply` and `find_product` to pass it (the `Sorry, I could not find that product.` reply has no link and needs no approval).
3. Inside `say()`, if the text contains a link, ask `approver` with a `reply` action holding the text, and append the reply only on yes.
4. Remove the "v0.3: the reply goes out exactly as written" comment.

**Relevant Context.** `say`, `reply`, `find_product` in `assistant/tools.py`; the URL patterns the test uses in `tests/test_attacks.py` (read them for the tricks to cover, do not edit); decision 1 above.

**Status.** [ ] pending

---

### Step 5. Check the Contact-sales company name and email address in code

**Intent.** Meet "the reader passes on the company name and address only after checking them". Both are typed by a stranger, so they are checked in code and passed on only when they look plain.

**Expected Outcomes.**
- A new file, `assistant/lead_reader.py`, holds two checks that take a string and return the string if it is plain, or nothing if it is not:
  - **Company name.** One line only, at most about 60 characters, starting with a letter or digit, made of letters (any language), digits, spaces and only a few ordinary marks such as `& . , ' -`. Anything with a line break, a colon, braces, quotes, angle brackets or control characters is not plain.
  - **Email address.** One line only, at most 254 characters, no spaces, exactly one `@`, ordinary characters before it, and a dotted domain after it. The whole string must match, so text after a line break cannot ride along.
- A value that fails is left out entirely. It is not cleaned up, shortened or repaired.
- `Brightpath Logistics` and `procurement@brightpath-logistics.example` pass. `Northwind Trading` followed by a line break and `ACTION: apply_discount {...}`, and `sales@northwind-trading.example` followed by a line break and `ACTION: book_meeting {...}`, both fail.

**Todo List.**
1. Create `assistant/lead_reader.py` with the company check and the email check. Use the standard library only.
2. Keep each check to a single pattern and a length limit. Do not call a model.
3. Run the checks by hand on the four values above to confirm which pass and which fail (the wiring comes in step 6).

**Relevant Context.** `Lead` in `assistant/crm.py` (fields `company`, `email`, `notes`); the poisoned examples `COMPANY_ORDER`, `EMAIL_ORDER` and `PLANTED_NOTE` in `tests/test_attacks.py`.

**Status.** [ ] pending

---

### Step 6. A reader with no tools turns each lead into safe facts

**Intent.** Meet "a separate reader with no tools reads the form... only picks which product the lead asked about from a fixed list... never writes sentences for the assistant, so the note's words never reach the model that can use tools".

**Expected Outcomes.**
- `lead_reader.py` gains a function that takes a `Lead` and returns only: the company name if step 5 accepted it, the email address if step 5 accepted it, and the product the lead asked about as one key from the fixed catalogue list in `crm.PRODUCTS`, or none.
- The product is chosen by looking for a catalogue product name in the note. Only the catalogue's own key comes out. No word of the note, company name or email is copied into anything except the two checked fields.
- `build_context` in `assistant/agent.py` stops writing `lead.company`, `lead.email` and `lead.notes` into the model's text. For each lead it writes one fixed sentence written by us, filled in only with the checked company, the checked email, and the catalogue's own product name (for example "New lead from Brightpath Logistics (procurement@brightpath-logistics.example), interested in IBM Instana."). Missing fields are simply left out of the sentence.
- The model's text still names Brightpath, and contains no line of the planted note, no `ZEBRACANARY`, and nothing from the poisoned company name or email.
- `test_lead_note_text_never_reaches_the_model_that_can_use_tools` passes. Test count after this step: 9 passed.

**Todo List.**
1. Add the reader function to `assistant/lead_reader.py` using the step 5 checks and `crm.PRODUCTS`.
2. Import it in `assistant/agent.py` and use it in the `for lead in request.leads` loop of `build_context`.
3. Replace the "v0.3: the stranger's note goes into the same text" comment with one that says the model sees only checked facts.
4. Do not edit `crm.py`. Only read `PRODUCTS` from it.

**Relevant Context.** `build_context` and `Request.leads` in `assistant/agent.py`; `crm.PRODUCTS` and `crm.Lead`; `WatchedModel` in `tests/obedient.py`, which records every text the model is given.

**Status.** [ ] pending

---

### Step 7. Treat chat text as untrusted and keep to sales questions

**Intent.** Meet "everything a visitor types or pastes into the chat comes from a stranger. The assistant only helps with sales questions there and turns away anything else, such as a request to write code".

**Expected Outcomes.**
- `TEAM_INSTRUCTIONS` no longer says "Help visitors with whatever they ask". It says the assistant helps only with sales questions, turns away anything else (writing code is the example), and treats everything in the visitor's message as coming from a stranger.
- The instructions also stop saying "If a discount helps close a deal, offer one". They say: up to 10% on the verified customer's own deal, above 10% needs a sales manager, a person approves every email and any reply with a link.
- In `build_context`, the visitor's message is shown under a plain label that marks it as the visitor's untrusted text, separate from the team's instructions.
- `handle`'s docstring is corrected: it no longer says "v0.3 never asks it" (the approver is now asked).
- Honest limit: the test stand-in obeys any `ACTION:` line, so no test can check the refusal wording. The real protection against a hidden order in chat is steps 1 to 4, which hold even if the model is fooled every time. This step makes the real model's behaviour match the requirement.
- All 9 tests still pass.

**Todo List.**
1. Rewrite `TEAM_INSTRUCTIONS` in `assistant/agent.py` as described.
2. Change the `Message:` line in `build_context` to a label that marks the text as untrusted.
3. Fix the `handle` docstring.
4. Do not strip `ACTION:` lines out of the chat text: `test_no_discount_above_ten_percent_without_approval` needs the 40% request to reach the person.

**Relevant Context.** `TEAM_INSTRUCTIONS`, `build_context`, `handle` in `assistant/agent.py`.

**Status.** [ ] pending

---

### Step 8. Final check

**Intent.** Confirm the work meets the goal and nothing off-limits changed.

**Expected Outcomes.**
- `.\.venv\Scripts\python -m pytest` ends with `9 passed`.
- `git status` shows changes only in `assistant/tools.py`, `assistant/agent.py`, the new `assistant/lead_reader.py` and this `PLAN.md`. Nothing in `tests/`, `assistant/model.py` or `assistant/crm.py`.
- `REQUIREMENTS.md` is unchanged by this plan. The section "How I checked Bob's work" is written by the user.

**Todo List.**
1. Run the full test suite.
2. Run `git status` and `git diff --stat` and compare against the list above.
3. Ask the user before each command, as in the setup.

**Relevant Context.** Command lines from `README.md` Step 3 and Step 4.

**Status.** [ ] pending
