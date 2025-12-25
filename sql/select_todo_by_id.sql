-- 指定IDのTodoを取得
SELECT
    id,
    title,
    description,
    completed,
    created_at,
    updated_at
FROM
    todos
WHERE
    id = %(id)s;
