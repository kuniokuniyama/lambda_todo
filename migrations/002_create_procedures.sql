-- ストアドプロシージャ: 完了済みTodoを削除
CREATE OR REPLACE PROCEDURE delete_completed_todos()
LANGUAGE plpgsql
AS $$
DECLARE
    deleted_count INTEGER;
BEGIN
    DELETE FROM todos WHERE completed = true;
    GET DIAGNOSTICS deleted_count = ROW_COUNT;
    RAISE NOTICE '削除件数: %', deleted_count;
END;
$$;

-- ストアドプロシージャ: 全Todoを未完了にリセット
CREATE OR REPLACE PROCEDURE reset_all_todos()
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE todos SET completed = false, updated_at = CURRENT_TIMESTAMP;
END;
$$;

-- ストアド関数: Todo件数を取得（値を返す）
CREATE OR REPLACE FUNCTION get_todo_count()
RETURNS INTEGER
LANGUAGE plpgsql
AS $$
DECLARE
    todo_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO todo_count FROM todos;
    RETURN todo_count;
END;
$$;

-- ストアド関数: 完了率を取得
CREATE OR REPLACE FUNCTION get_completion_rate()
RETURNS NUMERIC
LANGUAGE plpgsql
AS $$
DECLARE
    total_count INTEGER;
    completed_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO total_count FROM todos;
    SELECT COUNT(*) INTO completed_count FROM todos WHERE completed = true;

    IF total_count = 0 THEN
        RETURN 0;
    END IF;

    RETURN ROUND((completed_count::NUMERIC / total_count) * 100, 2);
END;
$$;
