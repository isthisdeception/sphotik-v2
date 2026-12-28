from django.db import migrations


KNOWN_PUBLISHER_BANGLISH = {
    'অন্যপ্রকাশ': 'Anyaprokash',
    'আদর্শ': 'Adarsha',
    'আনন্দ পাবলিশার্স': 'Ananda Publishers',
    'ইউপিএল (ইউনিভার্সিটি প্রেস লিমিটেড)': 'UPL (University Press Limited)',
    'ঐতিহ্য': 'Oitijjhya',
    'কথাপ্রকাশ': 'Kothaprokash',
    'প্রথমা প্রকাশন': 'Prothoma Prokashon',
    'বাতিঘর': 'Batighar',
    'বিশ্বসাহিত্য কেন্দ্র': 'Bishwo Shahitto Kendro',
    'বেঙ্গল পাবলিকেশন্স': 'Bengal Publications',
    'মাওলা ব্রাদার্স': 'Mowla Brothers',
    'সন্দেশ প্রকাশনী': 'Sondesh Prokashoni',
    'সন্ধানী প্রকাশনী': 'Sondhani Prokashoni',
}


def populate_banglish_names(apps, schema_editor):
    from apps.core.slugs import transliterate_bn_to_ascii

    Author = apps.get_model('library', 'Author')
    Publisher = apps.get_model('library', 'Publisher')

    for author in Author.objects.all():
        if author.name_en and author.name_en.strip():
            formatted = ' '.join(author.name_en.split()).title()
        else:
            formatted = ' '.join(transliterate_bn_to_ascii(author.name_bn).split()).title()
        if formatted != author.name_en:
            author.name_en = formatted[:160]
            author.save(update_fields=['name_en'])

    for pub in Publisher.objects.all():
        if pub.name_bn in KNOWN_PUBLISHER_BANGLISH:
            formatted = KNOWN_PUBLISHER_BANGLISH[pub.name_bn]
        elif pub.name_en and pub.name_en.strip():
            formatted = ' '.join(pub.name_en.split()).title()
        else:
            formatted = ' '.join(transliterate_bn_to_ascii(pub.name_bn).split()).title()
        if formatted != pub.name_en:
            pub.name_en = formatted[:160]
            pub.save(update_fields=['name_en'])


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('library', '0006_alter_author_options_alter_publisher_options_and_more'),
    ]

    operations = [
        migrations.RunPython(populate_banglish_names, noop),
    ]
