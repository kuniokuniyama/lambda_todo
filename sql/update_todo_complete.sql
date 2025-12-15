-- Todoを完了に更新
UPDATE todos
SET completed = true, updated_at = CURRENT_TIMESTAMP
WHERE id = %(id)s
RETURNING id, title, description, completed, created_at, updated_at;
