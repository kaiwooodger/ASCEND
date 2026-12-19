"""Request optional spatial artifacts before adapting them for the viewer."""

from ascend.layer3.lq.service import Layer31Service
from ascend.models.case import ASCENDCase
from ascend.visualization.biology.field_adapter import adapt_layer31_fields
from ascend.visualization.biology.viewer_models import Layer31ViewerData


def prepare_layer31_viewer_data(case: ASCENDCase) -> Layer31ViewerData:
    """Summary runs defer large arrays until a viewer needs the stored fields."""
    Layer31Service().materialise_visualisation_fields(case)
    return adapt_layer31_fields(case)
