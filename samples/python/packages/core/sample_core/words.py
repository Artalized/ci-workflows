# Copyright 2026 Dennis Logghe
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Access to the word list bundled as package data."""

from importlib import resources


def load_words() -> list[str]:
    """Return the bundled words, one per line, without blanks."""
    text = resources.files("sample_core").joinpath("data/words.txt").read_text(encoding="utf-8")
    return [line.strip() for line in text.splitlines() if line.strip()]
