-- 指定IDのTodoを削除
DELETE FROM todos
WHERE id = %(id)s
RETURNING id;
