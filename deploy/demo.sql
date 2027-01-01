BEGIN;

CREATE TEMP TABLE demo_seed (
    category_slug TEXT NOT NULL,
    category_title TEXT NOT NULL,
    word_text TEXT NOT NULL,
    hint_text TEXT NOT NULL
) ON COMMIT DROP;

INSERT INTO demo_seed (category_slug, category_title, word_text, hint_text) VALUES
    ('demo_food', 'Еда', 'пельмени', 'Их часто подают со сметаной'),
    ('demo_food', 'Еда', 'борщ', 'В этом блюде нередко встречается свёкла'),
    ('demo_food', 'Еда', 'блины', 'Их удобно сворачивать с начинкой'),
    ('demo_places', 'Места', 'библиотека', 'Здесь книги обычно стоят на полках'),
    ('demo_places', 'Места', 'вокзал', 'Отсюда многие отправляются в поездку'),
    ('demo_places', 'Места', 'музей', 'Здесь экспонаты рассказывают о прошлом');

INSERT INTO categories (slug, title)
SELECT DISTINCT category_slug, category_title
FROM demo_seed
ON CONFLICT (slug) DO NOTHING;

INSERT INTO words (category_id, text)
SELECT c.id, s.word_text
FROM demo_seed AS s
JOIN categories AS c ON c.slug = s.category_slug
ON CONFLICT (category_id, text) DO NOTHING;

INSERT INTO spy_hints (word_id, hint_text)
SELECT w.id, s.hint_text
FROM demo_seed AS s
JOIN categories AS c ON c.slug = s.category_slug
JOIN words AS w ON w.category_id = c.id AND w.text = s.word_text
ON CONFLICT (word_id, hint_text) DO NOTHING;

COMMIT;
