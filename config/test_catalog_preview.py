"""Independent offline HTTP contract tests for the isolated catalog preview."""
import hashlib
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit
from unittest import skipUnless
from unittest.mock import patch

from django.conf import settings
from django.contrib.staticfiles import finders
from django.test import SimpleTestCase


class PreviewLinks(HTMLParser):
    def __init__(self, response):
        super().__init__()
        self.recipe_ids = []
        self.feed(response.content.decode(response.charset))

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            path = urlsplit(dict(attrs).get('href', '')).path
            recipe = re.fullmatch(r'/recipes/(IRP-\d\d)/', path)
            if recipe:
                self.recipe_ids.append(recipe.group(1))


@skipUnless(getattr(settings, 'SETTINGS_MODULE', None) == 'config.catalog_preview',
            'Run with --settings=config.catalog_preview.')
class CatalogPreviewHTTPTests(SimpleTestCase):
    host = '127.0.0.1:8014'

    def get(self, path, data=None, **kwargs):
        return self.client.get(path, data, HTTP_HOST=kwargs.pop('host', self.host), **kwargs)

    def test_loopback_only_and_ordinary_app_routes_absent(self):
        self.assertEqual(self.get('/').status_code, 200)
        self.assertEqual(self.get('/', host='localhost:8014').status_code, 200)
        self.assertEqual(self.get('/', host='example.invalid').status_code, 400)
        self.assertEqual(self.get('/recipes/IRP-05/', host='example.invalid').status_code, 400)
        for path in ('/admin/', '/api/recipes/', '/accounts/login/', '/recipes/IRP-00/'):
            with self.subTest(path=path):
                self.assertEqual(self.get(path).status_code, 404)

    def test_preview_does_not_accept_post(self):
        for path in ('/', '/recipes/IRP-05/'):
            with self.subTest(path=path):
                self.assertEqual(self.client.post(path, HTTP_HOST=self.host).status_code, 405)

    def test_search_empty_staples_and_expected_catalog_ranking(self):
        baskets = (
            ([], []),
            (['oil', 'salt'], []),
            (['onion', 'oil'], []),
            (['potato', 'onion', 'oil', 'egg'], [1, 4, 8, 3, 5, 2]),
            (['rice', 'onion', 'oil'], [6, 7, 5]),
            (['lentil_dry', 'onion', 'potato', 'oil'], [8, 1, 4, 5]),
            (['tomato', 'zucchini', 'onion', 'oil', 'chickpea_dry'], [10, 3, 5]),
        )
        for ingredient_keys, order in baskets:
            with self.subTest(ingredient_keys=ingredient_keys):
                response = self.get('/', {'ingredient': ingredient_keys, 'servings': 2, 'search': 1})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(list(dict.fromkeys(PreviewLinks(response).recipe_ids)), [f'IRP-{i:02}' for i in order])

    def test_partial_cards_show_scaled_shortages_and_keep_optional_items_out(self):
        for guests in (2, 7):
            page = self.get('/', {'ingredient': ['potato', 'oil'], 'servings': guests})
            card = next(row for row in page.context['results'] if row['id'] == 'IRP-01')
            self.assertEqual(card['missing'], ['تخم‌مرغ'])
            detail = self.get(card['url'])
            egg = next(item for item in detail.context['ingredients'] if item['status'] == 'کمبود')
            self.assertContains(page, f"تخم‌مرغ · {egg['quantity']}")

    def test_ready_legumes_are_distinct_from_dry_stock(self):
        for rid, key, label, basket in (
            ('IRP-09', 'pinto_bean', 'لوبیا چیتی', ['tomato_paste', 'onion', 'oil']),
            ('IRP-10', 'chickpea', 'نخود', ['tomato', 'zucchini', 'onion', 'oil']),
        ):
            with self.subTest(recipe=rid):
                dry = self.get('/', {'ingredient': basket + [key + '_dry']})
                card = next(row for row in dry.context['results'] if row['id'] == rid)
                self.assertEqual(card['missing'], [label + ' آماده'])
                self.assertContains(dry, f'{label} رو اول بپز')
                self.assertContains(self.get(card['url']), 'نیاز به آماده‌سازی')
                ready = self.get('/', {'ingredient': basket + [key + '_cooked', key + '_dry']})
                card = next(row for row in ready.context['results'] if row['id'] == rid)
                self.assertEqual(card['missing'], [])
                self.assertNotContains(ready, f'{label} رو اول بپز')

    def test_oil_is_a_base_batch_reference_even_for_large_groups(self):
        for guests in (1, 4, 12, 100):
            with self.subTest(servings=guests):
                detail = self.get('/recipes/IRP-01/', {'servings': guests})
                oil = next(row for row in detail.context['ingredients'] if 'روغن' in row['name'])
                self.assertIn('نسخهٔ پایه حدود ۴ قاشق چای‌خوری', oil['household'])
                self.assertIn('۲۰ میلی‌لیتر', oil['quantity'])
                page = self.get('/', {'ingredient': ['potato', 'egg'], 'servings': guests})
                self.assertContains(page, 'روغن مایع · ' + oil['household'])

    def test_all_recipes_explain_each_single_shortage_at_the_selected_yield(self):
        from apps.kitchen.catalog_preview import load_catalog

        for recipe in load_catalog():
            required = [i['key'] for i in recipe['ingredients'] if not i['optional'] and i['key'] != 'water']
            for key in required:
                with self.subTest(recipe=recipe['id'], missing=key):
                    basket = [other for other in required if other != key]
                    page = self.get('/', {'ingredient': basket, 'servings': 7})
                    card = next(row for row in page.context['results'] if row['id'] == recipe['id'])
                    shortage, = card['shortages']
                    detail = self.get(card['url'])
                    missing, = [i for i in detail.context['ingredients'] if i['status'] == 'کمبود']
                    self.assertEqual(shortage['amount'], missing['household'] or missing['quantity'])
                    self.assertEqual(card['missing'], [shortage['name']])
                    self.assertContains(page, f"{shortage['name']} · {shortage['amount']}")

    def test_shopping_labels_and_potato_photo(self):
        response = self.get('/', {'ingredient': ['onion', 'oil', 'egg']})
        potato = next(row for row in response.context['results'] if row['id'] == 'IRP-01')
        self.assertIn('سیب‌زمینی', potato['missing'])
        self.assertContains(response, 'src="/static/kitchen/irp-01-card.jpg"', count=1)
        self.assertNotContains(response, 'src="/static/kitchen/irp-01.jpg"')

    def test_each_recipe_uses_its_own_image_on_the_card_and_detail(self):
        catalog = self.get('/')
        self.assertContains(catalog, 'class="dish-photo"', count=10)
        digests = set()
        for index in range(1, 11):
            recipe_id = f'IRP-{index:02}'
            with self.subTest(recipe=recipe_id):
                recipe = self.get(f'/recipes/{recipe_id}/')
                self.assertContains(recipe, 'class="dish-photo"', count=1)
                card = next(row for row in catalog.context['catalog'] if row['id'] == recipe_id)
                self.assertEqual(card['photo'], f'irp-{index:02}-card.jpg')
                for response, suffix in ((catalog, '-card'), (recipe, '')):
                    image = f'kitchen/irp-{index:02}{suffix}.jpg'
                    self.assertContains(response, f'src="/static/{image}"', count=1)
                    path = finders.find(image)
                    self.assertTrue(path)
                    data = Path(path).read_bytes()
                    self.assertTrue(data.startswith(b'\xff\xd8\xff') and data.endswith(b'\xff\xd9'))
                    digests.add(hashlib.sha256(data).digest())
        self.assertEqual(len(digests), 20)

    def test_preview_stylesheet_is_linked_for_home_and_detail(self):
        for path in ('/', '/recipes/IRP-05/'):
            self.assertContains(self.get(path), 'href="/static/kitchen/catalog_preview.css"')
        stylesheet = Path(finders.find('kitchen/catalog_preview.css')).read_text(encoding='utf-8')
        self.assertIn('.catalog-layout', stylesheet)
        self.assertIn('.detail-layout', stylesheet)
        self.assertRegex(stylesheet, r'@media\s*\(max-width:')

    def test_household_measures_keep_reference_units_and_batch_guidance(self):
        response = self.get('/recipes/IRP-05/', {'servings': 2})
        items = response.context['ingredients']
        by_quantity = {item['quantity']: item['household'] for item in items}
        self.assertEqual(by_quantity['۱۵۰ گرم'], 'حدود سه‌چهارم لیوان سرصاف')
        self.assertTrue(by_quantity['برای کنار گذاشتن: حدود ۱۳۳ میلی‌لیتر'].startswith('حدود نیم لیوان'))
        self.assertContains(response, 'اول حدود یک‌سوم لیوان (۸۹ میلی‌لیتر)')
        self.assertNotContains(response, 'برای سه سهم ۲۰۰')
        for guests, first_pour in ((1, '۴۴'), (3, '۱۳۳'), (7, '۳۱۱')):
            self.assertContains(self.get('/recipes/IRP-05/', {'servings': guests}),
                                f'لیوان ({first_pour} میلی‌لیتر)')
        self.assertContains(response, 'حدود سه‌چهارم لیوان سرصاف')
        self.assertContains(response, '(۱۵۰ گرم)')
        self.assertIn('کف ظرف هر نوبت را نازک چرب کن', next(item['household'] for item in items if 'روغن' in item['name']))

    def test_no_choice_and_back_navigation_keep_basket_and_count(self):
        selected = ['potato', 'onion', 'oil', 'egg']
        response = self.get('/', {'ingredient': selected, 'servings': 7, 'search': 1})
        self.assertEqual(response.context['exact_count'], 1)
        self.assertEqual(response.context['partial_count'], 5)
        declined = self.get(response.context['none_url'])
        self.assertEqual(declined.status_code, 200)
        self.assertTrue(declined.context['declined'])
        self.assertFalse(declined.cookies)
        self.assertEqual(declined.context['selected_keys'], sorted(selected))
        self.assertEqual(declined.context['servings'], 7)
        detail = self.get(response.context['results'][0]['url'])
        back_query = parse_qs(urlsplit(detail.context['back_url']).query)
        self.assertEqual(back_query, {'ingredient': sorted(selected), 'servings': ['7'], 'search': ['1']})

    def test_missing_or_modified_catalog_fails_closed(self):
        for failure in (ValueError('changed version'), OSError('missing file')):
            with patch('apps.kitchen.catalog_preview.load_catalog', side_effect=failure):
                self.assertEqual(self.get('/').status_code, 503)
                self.assertEqual(self.get('/recipes/IRP-05/').status_code, 503)

    def test_invalid_servings_does_not_return_a_scaled_recipe(self):
        for path in ('/', '/recipes/IRP-05/'):
            for invalid in ('0', '101', '2.5', 'words', '7' * 4400):
                with self.subTest(path=path, invalid=len(invalid)):
                    self.assertEqual(self.get(path, {'search': 1, 'servings': invalid}).status_code, 400)
            self.assertEqual(self.get(path, {'ingredient': ['water']}).status_code, 400)
            self.assertEqual(self.get(path, {'servings': ['2', '7']}).status_code, 400)
