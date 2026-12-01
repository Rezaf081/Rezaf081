from django.db import migrations


def strip_legacy_receipt_identifiers(apps, schema_editor):
    Receipt = apps.get_model("reports", "Receipt")
    for receipt in Receipt.objects.only("pk", "snapshot").iterator():
        snapshot = receipt.snapshot
        if isinstance(snapshot, dict) and "tracking_number" in snapshot:
            snapshot.pop("tracking_number", None)
            Receipt.objects.filter(pk=receipt.pk).update(snapshot=snapshot)


def keep_legacy_receipt_data(apps, schema_editor):
    # Removed display-only legacy metadata is intentionally not restored.
    pass


class Migration(migrations.Migration):
    dependencies = [
        ("insurance", "0001_initial"),
        ("reports", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(strip_legacy_receipt_identifiers, keep_legacy_receipt_data),
        migrations.RemoveField(
            model_name="insurancerecord",
            name="tracking_number",
        ),
    ]
