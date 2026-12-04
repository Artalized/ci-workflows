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
"""Render the bundled greeting template."""

from importlib import resources

from sample_core import load_words


def greet(name: str) -> str:
    """Return the greeting for name, ending with the first bundled word."""
    template = (
        resources.files("sample_greeter")
        .joinpath("templates/greeting.txt")
        .read_text(encoding="utf-8")
        .strip()
    )
    return template.format(name=name, word=load_words()[0])
