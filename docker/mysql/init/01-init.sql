-- 首次启动（数据卷为空）时由 MySQL 官方镜像自动执行。
-- 入口脚本已创建 book_db 并把权限授予 book_user@'%'，这里补上测试库。
CREATE DATABASE IF NOT EXISTS book_db_test
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

GRANT ALL PRIVILEGES ON book_db_test.* TO 'book_user'@'%';
FLUSH PRIVILEGES;
