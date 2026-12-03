# API based on the mechanics of `LastLetter` a game on Roblox

import json
import os
from random import randint
from time import time_ns


class LastLetterHandler:
    def __init__(self):
        self.config_packs = [
            "10000-english-words",
            "english-words-alpha",
            "english-words",
        ]

        self.config_progression = 3
        self.config_prefix_start = 1
        self.config_prefix_max = 10
        self.config_prefix_banned = []

        self.current_progression = 0
        self.prefix_size = 1
        self.words: list[str] = []
        self.available_prefixes: list[str] = []
        self.dynamic_words: list[str] = []
        self.dynamic_prefixes: list[str] = []

        self.default_cache_config = {}
        self.cache_json = {}

    def log(self, d: str, end="\n"):
        print(d, end=end)

    def cache(self):
        self.log("checking wordpack cache")
        self.config_packs = sorted(self.config_packs)

        if not os.path.exists("cache"):
            os.mkdir("cache")

        if not os.path.exists("cache/cache.json"):
            with open("cache/cache.json", "w") as f:
                json.dump(self.default_cache_config, f, indent=4)

        with open("cache/cache.json", "r") as f:
            self.cache_json = json.loads(f.read())

        for pack in self.cache_json:
            content = self.cache_json[pack]
            contains = sorted(content["packs"])

            if len(contains) != len(self.config_packs):
                continue

            valid = True

            for i in range(len(contains)):
                if contains[i] != self.config_packs[i]:
                    valid = False

                    break

            if not valid:
                continue

            return content["path"]

        return False

    def clean_words(self):
        self.log("cleaning words")

        word_count = len(self.words)

        for i, word in enumerate(self.words):
            self.words[i] = word.strip()
            if not i % 15:
                self.log(f"{i}/{word_count} words cleaned", end="\r")

    def init(self):
        self.log("loading word packs")

        exists = self.cache()

        if not exists:
            for pack in self.config_packs:
                self.load_pack(f"packs/{pack}.wordpack")

            pack_id = hex(time_ns())[2:].zfill(32)
            pack_path = f"cache/{pack_id}.wordpack"

            self.cache_json[pack_id] = {"packs": self.config_packs, "path": pack_path}

            with open(pack_path, "w") as f:
                f.writelines(f"{word}," for word in self.words)

            with open("cache/cache.json", "w") as f:
                json.dump(self.cache_json, f, indent=4)
        else:
            with open(exists, "r") as f:
                self.words = f.read().split(",")

            self.words.pop(-1)

        self.clean_words()
        self.dynamic_words = self.words.copy()
        self.log("loading available prefixes")

        for word in self.words:
            if word[0].lower() in self.available_prefixes:
                continue

            skip = False

            for prefix in self.config_prefix_banned:
                if word.lower().startswith(prefix):
                    skip = True

                    break

            if skip:
                continue

            self.available_prefixes.append(word[0].lower())

        self.dynamic_prefixes = self.available_prefixes.copy()
        self.prefix_size = self.config_prefix_start

        self.log("init complete")

    def reset(self):
        self.dynamic_words = self.words.copy()
        self.dynamic_prefixes = self.available_prefixes.copy()
        self.prefix_size = self.config_prefix_start

    def load_pack(self, path: str):
        with open(path, "r") as f:
            words = f.read().split(",")

        word_count = len(words)

        for index, word in enumerate(words):
            if not index % 5:
                print(f"{round((index / word_count) * 100)}% of words loaded", end="\r")

            if word in self.words or len(word) <= 1:
                continue

            self.words.append(word)

        self.words = sorted(self.words)

        self.log(
            f"loaded word pack {path} ({len(words)} words) ({len(self.words)} total)"
        )

    def get_init_prefix(self, max_choices=5):
        choices = []

        if max_choices >= len(self.dynamic_prefixes):
            return self.dynamic_prefixes

        while len(choices) < max_choices:
            prefix = self.dynamic_prefixes[randint(0, len(self.dynamic_prefixes) - 1)]

            if prefix in choices:
                continue

            choices.append(prefix)

        return choices

    def use_word(self, word: str, response_size=1):
        if not word.lower() in [w.lower() for w in self.dynamic_words]:
            return False

        self.dynamic_words.remove(word.lower())

        prefix_size = self.prefix_size
        available_words = []

        while prefix_size >= 1:
            available_words = self.get_words(word[-prefix_size:], limit=response_size)

            if len(available_words) > 0:
                break

            prefix_size -= 1

        if len(available_words) <= 1 and word[0] in self.dynamic_prefixes:
            self.dynamic_prefixes.remove(word[0])

        self.current_progression += 1

        if self.current_progression >= self.config_progression:
            self.current_progression = 0
            self.prefix_size += 1

        return available_words

    def get_words(self, prefix="", suffix="", limit=1) -> list[str]:
        available_words = []

        for word in self.dynamic_words:
            if not limit < 0 and len(available_words) >= limit:
                break

            if not word.startswith(prefix) or not word.endswith(suffix):
                continue

            available_words.append(word.lower())

        return available_words

    def create_prefix(self, word: str):
        return word[-self.prefix_size :]
