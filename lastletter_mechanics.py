# API based on the mechanics of `LastLetter` a game on Roblox

from random import randint


class LastLetterHandler:
    def __init__(self):
        self.config_packs = ["10000-english-words"]
        self.config_progression = 3
        self.config_prefix_start = 1
        self.config_prefix_max = 10
        self.config_prefix_banned = []

        self.prefix_size = 1
        self.words: list[str] = []
        self.available_prefixes: list[str] = []
        self.dynamic_words: list[str] = []
        self.dynamic_prefixes: list[str] = []

    def log(self, d: str):
        print(d)

    def init(self):
        self.log("loading word packs")

        for pack in self.config_packs:
            self.load_pack(f"packs/{pack}.wordpack")

        self.dynamic_words = self.words.copy()

        self.log("loading available prefixes")

        for word in self.words:
            if word[0] in self.available_prefixes:
                continue

            skip = False

            for prefix in self.config_prefix_banned:
                if word.startswith(prefix):
                    skip = True

                    break

            if skip:
                continue

            self.available_prefixes.append(word[0])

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
        if not word in self.dynamic_words:
            return False

        self.dynamic_words.remove(word)

        prefix_size = self.prefix_size
        available_words = []

        while prefix_size >= 1:
            available_words = self.get_words(word[-prefix_size:], limit=response_size)

            if len(available_words) > 0:
                break

            prefix_size -= 1

        if len(available_words) <= 1 and word[0] in self.dynamic_prefixes:
            self.dynamic_prefixes.remove(word[0])

        return available_words

    def get_words(self, prefix="", suffix="", limit=1) -> list[str]:
        available_words = []

        for word in self.dynamic_words:
            if not limit < 0 and len(available_words) >= limit:
                break

            if not word.startswith(prefix) or not word.endswith(suffix):
                continue

            available_words.append(word)

        return available_words

    def create_prefix(self, word: str):
        return word[-self.prefix_size :]
