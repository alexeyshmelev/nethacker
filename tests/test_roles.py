"""Public identity parsing and bounded startup routing, without an NLE dependency."""

import os
import unittest
from unittest.mock import patch

import bot
import roles


def observation(text="", *, message="", misc=(0, 0, 0)):
    return {"message": bytearray(message.encode("latin1")),
            "tty_chars": text.encode("latin1"), "misc": misc}


def attributes(role="Healer", race="human", gender="female", alignment="neutral"):
    sex = (gender + " ") if gender else ""
    return observation(
        f"Agent the {role}'s attributes:\n"
        f" You are a Rhizotomist, a level 1 {sex}{race} {role}.\n"
        f" You are {alignment}, on a mission for Hermes\n"
        " who is opposed by Athena (lawful) and Poseidon (chaotic).",
        misc=(0, 0, 1))


class Driver:
    def __init__(self):
        self.resets = []
        self.observations = []

    def reset(self, initial):
        self.resets.append(initial)

    def act(self, current):
        self.observations.append(current)
        return 99

    def close(self):
        pass


class Bot(bot.Bot):
    def _get(self, module_name):
        return self._drivers.setdefault(module_name, Driver())


class IdentityParserTests(unittest.TestCase):
    def test_complete_welcome_and_truncated_welcome_keep_existing_behavior(self):
        self.assertEqual(roles.identity(observation(message="Hello Agent! You are a neutral female human Healer.")),
                         "hea-hum-neu-fem")
        self.assertEqual(roles.identity(observation("Agent the Digger", message="You are a lawful male dwarven")),
                         "arc-dwa-law-mal")

    def test_calendar_replacement_yields_only_known_role_until_probe(self):
        self.assertEqual(roles.identity(observation("Agent the Rhizotomist", message="You are lucky! Full moon tonight.")),
                         "hea")
        self.assertFalse(roles.is_complete_identity("hea"))

    def test_attributes_use_hero_alignment_not_opposed_gods(self):
        self.assertEqual(roles.identity(attributes()), "hea-hum-neu-fem")
        self.assertEqual(roles.identity(attributes(race="gnomish", gender="male")), "hea-gno-neu-mal")

    def test_implicit_gender_is_carried_by_role_name(self):
        for role, race, alignment, expected in (
                ("Cavewoman", "dwarven", "lawful", "cav-dwa-law-fem"),
                ("Caveman", "human", "neutral", "cav-hum-neu-mal"),
                ("Priestess", "elven", "chaotic", "pri-elf-cha-fem"),
                ("Valkyrie", "human", "neutral", "val-hum-neu-fem")):
            with self.subTest(role=role):
                self.assertEqual(roles.identity(attributes(role, race, "", alignment)), expected)

    def test_partial_attributes_do_not_guess_race_or_alignment(self):
        self.assertIsNone(roles.identity(observation(
            "Agent the Healer's attributes: You are a Rhizotomist, a level 1 female human Healer.")))
        self.assertFalse(roles.is_complete_identity("hea-human-neu-fem"))
        self.assertFalse(roles.is_complete_identity(None))


class StartupRoutingTests(unittest.TestCase):
    def setUp(self):
        self.commands = patch.object(bot, "_startup_command", side_effect={"ATTRIBUTES": 24, "ESC": 27}.__getitem__)
        self.commands.start()
        self.environment = patch.dict(os.environ, {"JF_ROLE_CFG": "", "NHBOT_ROUTE": "", "NHBOT_NO_SPECIALISTS": ""})
        self.environment.start()

    def tearDown(self):
        self.environment.stop()
        self.commands.stop()

    def test_complete_welcome_does_not_add_actions(self):
        agent = Bot()
        initial = observation(message="You are a neutral female human Healer.")
        agent.reset(initial)
        self.assertEqual(agent._driver_module, "adapter_pf_hh")
        self.assertEqual(agent.act(initial), 99)
        self.assertEqual(agent._probe_actions, 0)

    def test_probe_closes_menu_before_selecting_specialist(self):
        agent = Bot()
        initial = observation("Agent the Rhizotomist", message="You are lucky! Full moon tonight.")
        agent.reset(initial)
        self.assertEqual(agent.act(initial), 24)
        self.assertEqual(agent.act(attributes(race="gnomish")), 27)
        self.assertIsNone(agent._driver)
        resumed = observation("Agent the Rhizotomist")
        self.assertEqual(agent.act(resumed), 99)
        self.assertEqual(agent._identity, "hea-gno-neu-fem")
        self.assertEqual(agent._driver_module, "adapter_pf_hg")
        self.assertIs(agent._driver.observations[0], resumed)
        self.assertEqual(agent._probe_actions, 2)

    def test_original_calendar_message_is_retained_and_copied(self):
        agent = Bot()
        initial = observation("Agent the Troglodyte", message="You are lucky! Full moon tonight.")
        agent.reset(initial)
        initial["message"][:] = b"overwritten by menu"
        agent.act(initial)
        agent.act(attributes("Cavewoman", "dwarven", "", "lawful"))
        agent.act(observation("Agent the Troglodyte"))
        reset_message = agent._driver.resets[0]["message"].decode("latin1")
        self.assertEqual(reset_message, "You are lucky! Full moon tonight.")

    def test_exact_identity_overrides_receive_recovered_identity(self):
        agent = Bot()
        initial = observation("Agent the Troglodyte")
        agent.reset(initial)
        agent.act(initial)
        agent.act(attributes("Cavewoman", "dwarven", "", "lawful"))
        with patch.object(roles, "apply") as apply:
            agent.act(observation("Agent the Troglodyte"))
        apply.assert_called_once_with("cav-dwa-law-fem")

    def test_initial_prompt_is_dismissed_before_attributes(self):
        agent = Bot()
        initial = observation("Agent the Rhizotomist", misc=(0, 0, 1))
        agent.reset(initial)
        self.assertEqual(agent.act(initial), 27)
        self.assertEqual(agent.act(observation("Agent the Rhizotomist")), 24)

    def test_stale_menu_has_bounded_fallback_without_specialist(self):
        agent = Bot()
        initial = observation("Agent the Rhizotomist")
        agent.reset(initial)
        self.assertEqual(agent.act(initial), 24)
        for _ in range(agent.IDENTITY_PROBE_MAX_ACTIONS - 1):
            self.assertEqual(agent.act(attributes()), 27)
            self.assertIsNone(agent._driver)
        self.assertEqual(agent.act(attributes()), 99)
        self.assertEqual(agent._driver_module, "adapter")
        self.assertEqual(agent._probe_actions, agent.IDENTITY_PROBE_MAX_ACTIONS)

    def test_missing_attributes_falls_back_without_repeated_command(self):
        agent = Bot()
        initial = observation("Agent the Rhizotomist")
        agent.reset(initial)
        self.assertEqual(agent.act(initial), 24)
        self.assertEqual(agent.act(initial), 99)
        self.assertEqual(agent._driver_module, "adapter")

    def test_reset_discards_previous_identity_and_probe(self):
        agent = Bot()
        agent.reset(observation(message="You are a neutral female human Healer."))
        agent.reset(observation("Agent the Troglodyte"))
        self.assertIsNone(agent._driver)
        self.assertEqual(agent._identity, "cav")
        self.assertEqual(agent._probe_actions, 0)


if __name__ == "__main__":
    unittest.main()
