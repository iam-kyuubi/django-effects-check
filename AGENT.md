---
name: effects
description: After changing a Django project, find what the change altered in behaviour and tell the developer what you did not mention. Use when you finish a code change, or when asked what your change altered.
---

# What did my change alter?

Do this after your change is written and before you say you are done.

## 1. Write your summary first

In two or three sentences, what you changed on purpose. Keep it as written: you will judge every finding against it, not against what you
learn afterwards.

## 2. Write probes

A probe is a pytest file in `.effects/probes/` that **does things and asserts nothing**. The tool records what each one did on the old code and
on the new code (responses, errors, database rows, emails, calls to mocks) and compares.

```python
# dir: shop/tests
import pytest
from django.urls import reverse
from probe_kit import call


@pytest.mark.django_db
def test_checkout(client, django_user_model):
    user = django_user_model.objects.create_user("u", password="p")
    client.force_login(user)
    client.post(reverse("checkout"), {"sku": "A1", "qty": 2})
    client.post(reverse("checkout"), {"sku": "A1", "qty": 0})
    client.get(reverse("orders"))
```

- The first line, `# dir:`, is a test folder of the project: the probe runs there, so that folder's fixtures work. Use `.` if unsure.
- HTTP requests through the test client are recorded by themselves. For anything else use `call("label", function, args...)`, which records the
  result or the exception and never fails the probe.
- Aim at every changed line, and at who else uses what you changed. Include the dull cases: empty, missing, repeated, not logged in, another
  user's object, non-ASCII text, old data already in the database, each value of a setting.
- Mock anything that leaves the machine (HTTP calls, queues, payment).

## 3. Run

```
python {effects} check
```

Use the project's own Python. It compares with `HEAD`; if you have committed, add `--base <the commit before your work>`.

**If the change upgrades a library**, the old side needs the old library: make a second environment with the packages from before the change and add
`--old-python <that environment's python>`. `check` prints which versions differ and where each side's library code is. Read the changelog and the
code of what moved, and write probes for what the project uses of it: defaults, errors, timeouts, stored formats.

- `NOT CHECKED`: the probe is broken or did nothing. Fix it.
- `NOT REACHED`: no probe ran these changed lines. Add one that does.
- A probe you expected to differ and that is not listed: look it up in `.effects/out/findings.json` before you trust it.

Repeat until both are gone, at most three rounds. What is still unchecked after that stays in the report.

## 4. Label every difference

In `.effects/labels.json`, keyed by the headings `check` printed:

```json
{
  "checkout::test_checkout": ["not mentioned", "A quantity of 0 now creates an order instead of being refused"]
}
```

- `announced` only if your summary from step 1 said it. "Probably implied" is `not mentioned`.
- One sentence in plain words about what a user of the system would see. Findings with the same cause get the same sentence.
- If one probe shows an announced change and an unannounced one, label it `not mentioned` and describe that one.
- Read all its lines before writing the sentence, errors first.

## 5. Report

```
python {effects} report
```

Give the developer your summary and this report, including "Not checked". Do not silently fix an unannounced change and leave it out: say it
happened, then ask or fix as the developer would want.
