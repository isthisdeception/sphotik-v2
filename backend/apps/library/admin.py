from django.contrib import admin

from apps.library.models import Book, BookRequest, Category, SavedBook


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('display_order', 'name_bn', 'name_en', 'slug')
    prepopulated_fields = {'slug': ('name_en',)}
    ordering = ('display_order', 'id')


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = (
        'title_bn',
        'author_bn',
        'category',
        'mrp',
        'sale_price',
        'available_copies',
        'can_buy_new',
        'is_featured',
    )
    list_filter = ('category', 'can_buy_new', 'is_featured', 'cover_palette')
    search_fields = ('title_bn', 'author_bn', 'publisher_bn', 'slug')
    prepopulated_fields = {'slug': ('title_bn',)}


@admin.register(SavedBook)
class SavedBookAdmin(admin.ModelAdmin):
    list_display = ('user', 'book', 'created_at')
    search_fields = ('user__full_name_bn', 'book__title_bn')


@admin.register(BookRequest)
class BookRequestAdmin(admin.ModelAdmin):
    list_display = ('title_bn', 'author_bn', 'publisher_bn', 'status', 'user', 'created_at')
    list_filter = ('status',)
    search_fields = ('title_bn', 'author_bn', 'publisher_bn')
