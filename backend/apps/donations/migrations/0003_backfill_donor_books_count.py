from django.db import migrations


def backfill_books_donated_count(apps, schema_editor):
    Donor = apps.get_model('donations', 'Donor')
    DonatedBook = apps.get_model('donations', 'DonatedBook')
    for donor in Donor.objects.filter(books_donated_count=0):
        cnt = DonatedBook.objects.filter(donor_id=donor.pk).count()
        if cnt:
            donor.books_donated_count = cnt
            donor.save(update_fields=['books_donated_count'])


class Migration(migrations.Migration):
    dependencies = [
        ('donations', '0002_alter_donor_options_donor_books_donated_count_and_more'),
    ]

    operations = [
        migrations.RunPython(backfill_books_donated_count, migrations.RunPython.noop),
    ]
