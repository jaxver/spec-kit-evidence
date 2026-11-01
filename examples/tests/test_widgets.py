import pytest
from widgets import Catalogue


def test_create_widget():
    catalogue = Catalogue()
    catalogue.create("bolt")
    assert catalogue.names() == ["bolt"]


def test_widget_names_are_unique():
    catalogue = Catalogue()
    catalogue.create("bolt")
    with pytest.raises(ValueError):
        catalogue.create("bolt")


@pytest.mark.skip(reason="export service is not available in CI")
def test_export_widgets_as_csv():
    catalogue = Catalogue()
    catalogue.create("bolt")
    assert catalogue.export_csv() == "name\nbolt\n"
