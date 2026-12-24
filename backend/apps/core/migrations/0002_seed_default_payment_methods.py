from django.db import migrations

DEFAULT_METHODS = [
    {
        'slug': 'bkash',
        'name_bn': 'বিকাশ',
        'type_bn': 'মার্চেন্ট / সেন্ড মানি',
        'account_number': '01711-000124',
        'account_number_bn': '০১৭১১-০০০১২৪',
        'instruction_bn': 'বিকাশ অ্যাপ থেকে সেন্ড মানি করে নিচে Transaction ID লিখুন।',
        'is_active': True,
        'display_order': 1,
    },
    {
        'slug': 'nagad',
        'name_bn': 'নগদ',
        'type_bn': 'পার্সোনাল (সেন্ড মানি)',
        'account_number': '01811-000248',
        'account_number_bn': '০১৮১১-০০০২৪৮',
        'instruction_bn': 'নগদ অ্যাপ থেকে সেন্ড মানি করে নিচে Transaction ID লিখুন।',
        'is_active': True,
        'display_order': 2,
    },
    {
        'slug': 'rocket',
        'name_bn': 'রকেট',
        'type_bn': 'পার্সোনাল (সেন্ড মানি)',
        'account_number': '01911-000369-7',
        'account_number_bn': '০১৯১১-০০০৩৬৯-৭',
        'instruction_bn': 'রকেট থেকে সেন্ড মানি করে নিচে Transaction ID লিখুন।',
        'is_active': True,
        'display_order': 3,
    },
]


def seed_payment_methods(apps, schema_editor):
    PaymentMethod = apps.get_model('core', 'PaymentMethod')
    for row in DEFAULT_METHODS:
        PaymentMethod.objects.get_or_create(slug=row['slug'], defaults=row)


class Migration(migrations.Migration):
    dependencies = [
        ('core', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed_payment_methods, migrations.RunPython.noop),
    ]
