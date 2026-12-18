# Validate inspection snapshots and compare their recorded conditions.

from dataclasses import dataclass

from .models import InspectionComponent, InspectionItem, InspectionType, ItemCondition


COMPLETED_CONDITIONS = tuple(
    (value, label) for value, label in ItemCondition.choices if value != ItemCondition.NOT_TESTED
)
COMPLETED_VALUES = tuple(value for value, _ in COMPLETED_CONDITIONS)


class InspectionDataError(ValueError):
    """The submitted or stored inspection data is incomplete or invalid."""


# Normalise optional text and reject null characters before storage.
def clean_notes(value):
    if not isinstance(value, str) or '\x00' in value:
        raise InspectionDataError('Enter valid text for notes and observations.')
    return value.strip()


# Require one tested condition per component for a complete baseline.
def completed_items(items):
    """Index a complete checklist by component, rejecting ambiguous records."""
    by_component = {}
    for item in items:
        if item.component not in InspectionComponent.values or item.component in by_component:
            raise InspectionDataError('Use each required component exactly once.')
        if item.condition not in COMPLETED_VALUES:
            raise InspectionDataError('Select a tested condition for every component.')
        by_component[item.component] = item
    if len(by_component) != len(InspectionComponent):
        raise InspectionDataError('Supply a condition for all five components.')
    return by_component


# Check the snapshot belongs to this loan and has the requested type.
# Only the borrower's collection can provide its baseline.
def saved_items(loan, inspection, inspection_type):
    if (
        inspection is None or inspection.pk is None
        or inspection.loan_id != loan.pk or inspection.inspection_type != inspection_type
        or (inspection_type == InspectionType.COLLECTION and inspection.inspected_by_id != loan.student_id)
    ):
        raise InspectionDataError('The required inspection is missing or inconsistent.')
    return completed_items(inspection.items.all())


# Pair component records and track wording changes separately.
@dataclass(frozen=True)
class ComponentComparison:
    component_label: str
    collection: InspectionItem
    returned: InspectionItem

    @property
    def changed(self):
        return self.collection.condition != self.returned.condition

    @property
    def observations_changed(self):
        return self.collection.observations != self.returned.observations


# Summarise recorded condition changes and derive the unchanged count.
@dataclass(frozen=True)
class ConditionComparison:
    components: tuple[ComponentComparison, ...]

    @property
    def changed_count(self):
        return sum(item.changed for item in self.components)

    @property
    def unchanged_count(self):
        return len(self.components) - self.changed_count


# Compare collection and return conditions using component identifiers.
# Track condition changes separately from wording differences. Staff use
# the findings to decide on reuse. The comparison cannot establish liability.
def compare_conditions(loan, collection, returned):
    before = saved_items(loan, collection, InspectionType.COLLECTION)
    after = saved_items(loan, returned, InspectionType.RETURN)
    if returned.inspected_at < collection.inspected_at:
        raise InspectionDataError('The inspection dates are out of order.')
    return ConditionComparison(tuple(
        ComponentComparison(label, before[component], after[component])
        for component, label in InspectionComponent.choices
    ))
