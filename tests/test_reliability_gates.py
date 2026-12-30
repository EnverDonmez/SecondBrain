"""Delivery gates keep the guarantees the reliability levels document."""

import secrets

from second_brain.models import OWNER, EventInput, Principal
from second_brain.reliability import Check, Rule, Task
from second_brain.reliability.models import UNVERIFIED_CLIENT_VERSION, ScriptedAdapter
from second_brain.reliability.prevention import registry_digest
from second_brain.reliability.validation import Validators


def task(**kwargs):
    return Task(id="synthetic-task", query="Prepare a response", scope="demo", max_corrections=0, **kwargs)


def agent():
    return Principal(role="agent", scopes=["demo"], permissions=["read", "propose", "capture"])


def add_rule(brain, rule):
    event = brain.events.ingest(
        EventInput(
            source="synthetic-test",
            source_id=secrets.token_hex(8),
            actor="user",
            text="Require the declared output checks for this synthetic task.",
            scope="demo",
        ),
        OWNER,
    )
    record = brain.reliability.policies.propose(rule, [event["id"]], OWNER, "demo")
    return brain.memory.commit(record["id"], OWNER)


def test_level_b_needs_a_blocking_source_check(brain):
    add_rule(brain, Rule(id="json", priority="P0", checks=[Check(id="json", validator="json_object")]))
    add_rule(brain, Rule(id="sources", priority="P3", checks=[Check(id="src", validator="source_support")]))
    result = brain.reliability.run(task(level="B"), agent(), ScriptedAdapter(["{}"]))
    assert not result.delivered and "source_validation_required" in result.diagnostics


def test_model_scoped_rule_blocks_unverified_client_output(brain):
    add_rule(
        brain,
        Rule(
            id="model_rule",
            priority="P0",
            model_names=["synthetic-model"],
            checks=[Check(id="json", validator="json_object")],
        ),
    )
    client = ScriptedAdapter(["not json"], name="client-submitted", version=UNVERIFIED_CLIENT_VERSION)
    result = brain.reliability.run(task(), agent(), client)
    assert not result.delivered and "model_scope_unknown" in result.diagnostics


def compiled(source, filename):
    namespace = {"__name__": "second_brain.synthetic_validators"}
    exec(compile(source, filename, "exec"), namespace)  # noqa: S102 -- fixed test source
    return namespace["validator"]


VALIDATOR = "def helper(x):\n    return x == 1\n\ndef validator(*args):\n    return helper(1)\n"


def digest(fn):
    validators = Validators()
    validators.registry = {"synthetic": fn}
    return registry_digest(validators)


def test_validator_digest_ignores_location_but_follows_helpers():
    base = digest(compiled(VALIDATOR, "/checkout-a/validation.py"))
    assert digest(compiled(VALIDATOR, "/checkout-b/validation.py")) == base
    assert digest(compiled("\n\n" + VALIDATOR, "/checkout-a/validation.py")) == base
    changed_helper = VALIDATOR.replace("x == 1", "x == 2")
    assert digest(compiled(changed_helper, "/checkout-a/validation.py")) != base
