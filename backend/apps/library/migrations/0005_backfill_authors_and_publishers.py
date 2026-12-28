from django.db import migrations


def backfill_authors_and_publishers(apps, schema_editor):
    Author = apps.get_model('library', 'Author')
    Publisher = apps.get_model('library', 'Publisher')
    Book = apps.get_model('library', 'Book')

    from apps.core.slugs import generate_unique_slug

    author_cache = {a.name_bn: a for a in Author.objects.all()}
    publisher_cache = {p.name_bn: p for p in Publisher.objects.all()}

    for book in Book.objects.all().order_by('id'):
        changed_fields = []

        if not book.author_id and book.author_bn and book.author_bn.strip():
            clean_author = book.author_bn.strip()
            author_obj = author_cache.get(clean_author)
            if author_obj is None:
                first_en = (
                    book.author_banglish[0]
                    if isinstance(book.author_banglish, list) and book.author_banglish
                    else ''
                )
                author_obj = Author(name_bn=clean_author, name_en=first_en)
                author_obj.slug = generate_unique_slug(
                    author_obj,
                    first_en,
                    clean_author,
                    max_length=120,
                    fallback='author',
                )
                author_obj.save()
                author_cache[clean_author] = author_obj
            book.author_id = author_obj.pk
            changed_fields.append('author')

        if not book.publisher_id and book.publisher_bn and book.publisher_bn.strip():
            clean_pub = book.publisher_bn.strip()
            pub_obj = publisher_cache.get(clean_pub)
            if pub_obj is None:
                pub_obj = Publisher(name_bn=clean_pub, default_discount_percent=20)
                pub_obj.slug = generate_unique_slug(
                    pub_obj,
                    '',
                    clean_pub,
                    max_length=120,
                    fallback='publisher',
                )
                pub_obj.save()
                publisher_cache[clean_pub] = pub_obj
            book.publisher_id = pub_obj.pk
            changed_fields.append('publisher')

        if changed_fields:
            book.save(update_fields=changed_fields)


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('library', '0004_author_publisher_alter_book_author_bn_and_more'),
    ]

    operations = [
        migrations.RunPython(backfill_authors_and_publishers, noop),
    ]
