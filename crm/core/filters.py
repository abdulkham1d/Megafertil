"""List filters with a default other than "all" (Django's built-in filters default to
"all", which is wrong for work queues: escalations open by default, KB entries
awaiting review by default)."""

from __future__ import annotations

from django.contrib import admin
from django.utils.translation import gettext_lazy as _


class DefaultBooleanFilter(admin.SimpleListFilter):
    """Subclass and set `parameter_name`, `title`, `default` ("yes"/"no"), `labels`."""

    default = "no"
    labels = {"yes": _("Yes"), "no": _("No")}
    all_label = _("All")

    def lookups(self, request, model_admin):
        return (("yes", self.labels["yes"]), ("no", self.labels["no"]), ("all", self.all_label))

    def effective_value(self) -> str:
        return self.value() or self.default

    def queryset(self, request, queryset):
        value = self.effective_value()
        if value == "all":
            return queryset
        return queryset.filter(**{self.parameter_name: value == "yes"})

    def choices(self, changelist):
        # Replace Django's implicit "All" (selected when value is None) with our lookups,
        # marking the default as selected when no value is in the query string.
        for lookup, title in self.lookup_choices:
            yield {
                "selected": self.effective_value() == str(lookup),
                "query_string": changelist.get_query_string({self.parameter_name: lookup}),
                "display": title,
            }
