-- 新規Todo登録
INSERT INTO todos (title, description, completed)
VALUES (%(title)s, %(description)s, %(completed)s)
RETURNING id, title, description, completed, created_at, updated_at;
