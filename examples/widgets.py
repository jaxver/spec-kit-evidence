"""In-memory widget catalogue: the code under test for the spec-evidence example."""


class Catalogue:
    def __init__(self) -> None:
        self._names: list[str] = []

    def create(self, name: str) -> None:
        if name in self._names:
            raise ValueError(f"duplicate widget name: {name}")
        self._names.append(name)

    def names(self) -> list[str]:
        return list(self._names)

    def export_csv(self) -> str:
        return "name\n" + "".join(f"{name}\n" for name in self._names)
