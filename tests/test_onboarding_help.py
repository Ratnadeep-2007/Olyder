import argparse
import shlex

from olyder.cli import parser


def leaves(command, prefix=()):
    yield command, prefix
    for action in command._actions:
        if isinstance(action, argparse._SubParsersAction):
            for name, child in action.choices.items():
                yield from leaves(child, (*prefix, name))


def test_all_help_examples_parse():
    cli = parser()
    for command, prefix in leaves(cli):
        assert command.epilog and command.epilog.startswith("Example: olyder "), prefix
        example = shlex.split(command.epilog.removeprefix("Example: olyder "))
        assert example[:len(prefix)] == list(prefix), prefix
        cli.parse_args(example)
