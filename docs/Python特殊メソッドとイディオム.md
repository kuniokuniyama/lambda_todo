# Python 特殊メソッドとイディオム（Java経験者向け）

このドキュメントでは、Java経験者がPythonを理解するために知っておくべき特殊メソッド（マジックメソッド）とPython独自の仕様について解説します。

---

## 目次

1. [特殊メソッド（マジックメソッド）](#1-特殊メソッドマジックメソッド)
2. [デコレータ](#2-デコレータ)
3. [コンテキストマネージャー（with文）](#3-コンテキストマネージャーwith文)
4. [ジェネレータとイテレータ](#4-ジェネレータとイテレータ)
5. [アンパック演算子](#5-アンパック演算子)
6. [内包表記](#6-内包表記)
7. [プロパティ](#7-プロパティ)
8. [抽象クラス](#8-抽象クラス)
9. [型ヒント](#9-型ヒント)

---

## 1. 特殊メソッド（マジックメソッド）

Pythonでは `__xxx__` 形式のメソッドを**特殊メソッド**または**マジックメソッド**と呼びます。
これらはPythonの組み込み機能と連携するために使用されます。

### 1.1 `__init__` - コンストラクタ

```python
# Python
class User:
    def __init__(self, name, age):
        self.name = name
        self.age = age

user = User("Alice", 30)
```

```java
// Java 相当
public class User {
    private String name;
    private int age;

    public User(String name, int age) {
        this.name = name;
        this.age = age;
    }
}
```

### 1.2 `__str__` と `__repr__` - 文字列表現

```python
class User:
    def __init__(self, name):
        self.name = name

    def __str__(self):
        """print() や str() で使用される（人間向け）"""
        return f"User: {self.name}"

    def __repr__(self):
        """デバッグ用の詳細な表現（開発者向け）"""
        return f"User(name='{self.name}')"

user = User("Alice")
print(user)        # User: Alice（__str__）
print(repr(user))  # User(name='Alice')（__repr__）
```

```java
// Java 相当
@Override
public String toString() {
    return "User: " + this.name;
}
```

### 1.3 `__call__` - インスタンスを関数として呼び出し

**最も重要な特殊メソッドの一つ。**インスタンスを関数のように `()` で呼び出せるようにします。

```python
class Multiplier:
    def __init__(self, factor):
        self.factor = factor

    def __call__(self, value):
        return value * self.factor

double = Multiplier(2)
result = double(5)  # 10（インスタンスを関数のように呼び出し）
```

```java
// Java 相当（Callableインターフェース）
public class Multiplier implements Function<Integer, Integer> {
    private int factor;

    public Multiplier(int factor) {
        this.factor = factor;
    }

    @Override
    public Integer apply(Integer value) {
        return value * factor;
    }
}

// 使用
Multiplier doubler = new Multiplier(2);
int result = doubler.apply(5);  // 10
```

**Lambda ハンドラーでの活用例:**

```python
class MyHandler:
    def __call__(self, event, context):
        return {"statusCode": 200}

# インスタンスをハンドラーとして登録
lambda_handler = MyHandler()

# Lambdaランタイムがこれを呼び出す
lambda_handler(event, context)  # __call__ が実行される
```

### 1.4 `__enter__` と `__exit__` - コンテキストマネージャー

`with` 文で使用されます。詳細は[3. コンテキストマネージャー](#3-コンテキストマネージャーwith文)を参照。

### 1.5 `__iter__` と `__next__` - イテレータ

```python
class Counter:
    def __init__(self, max_count):
        self.max_count = max_count
        self.count = 0

    def __iter__(self):
        return self

    def __next__(self):
        if self.count >= self.max_count:
            raise StopIteration
        self.count += 1
        return self.count

for num in Counter(3):
    print(num)  # 1, 2, 3
```

```java
// Java 相当
public class Counter implements Iterator<Integer> {
    @Override
    public boolean hasNext() { ... }

    @Override
    public Integer next() { ... }
}
```

### 1.6 `__getitem__` と `__setitem__` - インデックスアクセス

```python
class MyList:
    def __init__(self):
        self.data = {}

    def __getitem__(self, key):
        return self.data[key]

    def __setitem__(self, key, value):
        self.data[key] = value

my_list = MyList()
my_list["name"] = "Alice"  # __setitem__
print(my_list["name"])     # __getitem__ → "Alice"
```

### 1.7 `__len__` - 長さ取得

```python
class MyCollection:
    def __init__(self, items):
        self.items = items

    def __len__(self):
        return len(self.items)

col = MyCollection([1, 2, 3])
print(len(col))  # 3
```

### 1.8 `__eq__`, `__lt__` など - 比較演算子

```python
class Point:
    def __init__(self, x, y):
        self.x = x
        self.y = y

    def __eq__(self, other):
        """== 演算子"""
        return self.x == other.x and self.y == other.y

    def __lt__(self, other):
        """< 演算子"""
        return (self.x, self.y) < (other.x, other.y)

p1 = Point(1, 2)
p2 = Point(1, 2)
print(p1 == p2)  # True
```

```java
// Java 相当
@Override
public boolean equals(Object obj) { ... }

public int compareTo(Point other) { ... }
```

### 特殊メソッド一覧表

| メソッド | 用途 | Java相当 |
|---------|------|---------|
| `__init__` | コンストラクタ | コンストラクタ |
| `__str__` | 文字列化（人間向け） | `toString()` |
| `__repr__` | 文字列化（開発者向け） | - |
| `__call__` | `()` で呼び出し可能に | `Callable.call()` |
| `__enter__`/`__exit__` | with文 | try-with-resources |
| `__iter__`/`__next__` | for文で反復 | `Iterator` |
| `__getitem__`/`__setitem__` | `[]` アクセス | `get()`/`set()` |
| `__len__` | `len()` | `size()` |
| `__eq__` | `==` | `equals()` |
| `__hash__` | ハッシュ値 | `hashCode()` |
| `__add__` | `+` 演算子 | - |

---

## 2. デコレータ

デコレータは**関数やクラスを修飾（ラップ）する**機能です。Javaのアノテーションに似ていますが、**実行時に動作を変更**できる点が異なります。

### 2.1 基本的なデコレータ

```python
def my_decorator(func):
    def wrapper(*args, **kwargs):
        print("Before")
        result = func(*args, **kwargs)
        print("After")
        return result
    return wrapper

@my_decorator
def say_hello():
    print("Hello!")

say_hello()
# 出力:
# Before
# Hello!
# After
```

**デコレータは以下と同じ:**

```python
def say_hello():
    print("Hello!")

say_hello = my_decorator(say_hello)  # 関数を置き換え
```

### 2.2 引数付きデコレータ

```python
def repeat(times):
    def decorator(func):
        def wrapper(*args, **kwargs):
            for _ in range(times):
                result = func(*args, **kwargs)
            return result
        return wrapper
    return decorator

@repeat(times=3)
def greet(name):
    print(f"Hello, {name}!")

greet("Alice")
# Hello, Alice!
# Hello, Alice!
# Hello, Alice!
```

### 2.3 本プロジェクトでの使用例

```python
# shared/logger.py の @handler_wrapper
@handler_wrapper(name="Todo一覧取得")
def lambda_handler(event, context):
    # この関数は handler_wrapper でラップされる
    # - 開始/終了ログ
    # - エラーハンドリング
    # - 処理時間計測
    return {"success": True, "todos": [...]}
```

### 2.4 Java との比較

```java
// Java のアノテーション（コンパイル時/実行時に情報を提供）
@Override
public String toString() { ... }

@Transactional
public void saveUser(User user) { ... }
```

```python
# Python のデコレータ（実行時に動作を変更）
@override  # 型チェッカー用（動作は変わらない）
def to_string(self): ...

@transactional  # 実際にトランザクション処理をラップ
def save_user(user): ...
```

**重要な違い:**
- Java アノテーション: メタデータを付与（別のフレームワークが処理）
- Python デコレータ: 関数自体を置き換え/ラップ

---

## 3. コンテキストマネージャー（with文）

リソースの自動クリーンアップを保証する仕組みです。Javaの try-with-resources に相当します。

### 3.1 基本的な使い方

```python
# ファイル操作
with open("file.txt", "r") as f:
    content = f.read()
# ブロックを抜けると自動的に f.close() が呼ばれる
```

```java
// Java 相当
try (FileReader f = new FileReader("file.txt")) {
    // ...
} // 自動的に f.close()
```

### 3.2 自作コンテキストマネージャー（クラス版）

```python
class DatabaseConnection:
    def __enter__(self):
        """with ブロック開始時に呼ばれる"""
        self.conn = create_connection()
        return self.conn

    def __exit__(self, exc_type, exc_val, exc_tb):
        """with ブロック終了時に呼ばれる（例外発生時も）"""
        self.conn.close()
        return False  # 例外を再送出

with DatabaseConnection() as conn:
    conn.execute("SELECT * FROM users")
# 自動的に conn.close()
```

### 3.3 自作コンテキストマネージャー（デコレータ版）

```python
from contextlib import contextmanager

@contextmanager
def database_connection():
    conn = create_connection()
    try:
        yield conn  # ここで with ブロックの処理が実行
    finally:
        conn.close()

with database_connection() as conn:
    conn.execute("SELECT * FROM users")
```

### 3.4 本プロジェクトでの使用例

```python
# shared/db_connection.py
@contextmanager
def get_cursor(schema=None):
    conn = get_connection(schema)
    try:
        cur = conn.cursor(row_factory=dict_row)
        yield conn, cur  # タプルで返す
    finally:
        conn.close()

# 使用
with get_cursor() as (conn, cur):
    cur.execute("SELECT * FROM todos")
    rows = cur.fetchall()
# 自動的に conn.close()
```

---

## 4. ジェネレータとイテレータ

### 4.1 ジェネレータ関数

`yield` を使って値を逐次生成する関数です。**メモリ効率が良い**のが特徴です。

```python
def count_up(max_num):
    """1からmax_numまで順番に返すジェネレータ"""
    n = 1
    while n <= max_num:
        yield n  # ここで一時停止し、値を返す
        n += 1

for num in count_up(3):
    print(num)  # 1, 2, 3
```

### 4.2 リストとジェネレータの比較

```python
# リスト: 全データをメモリに保持
numbers = [x * 2 for x in range(1000000)]  # 大量のメモリ使用

# ジェネレータ: 必要な時に計算
numbers = (x * 2 for x in range(1000000))  # メモリ効率が良い
```

### 4.3 Java との比較

```java
// Java の Stream に似ている
Stream.iterate(1, n -> n + 1)
      .limit(3)
      .forEach(System.out::println);
```

---

## 5. アンパック演算子

### 5.1 `*` - リストのアンパック

```python
def greet(a, b, c):
    print(f"{a}, {b}, {c}")

args = ["Hello", "World", "!"]
greet(*args)  # greet("Hello", "World", "!") と同じ
```

### 5.2 `**` - 辞書のアンパック

```python
def connect(host, port, timeout):
    print(f"Connecting to {host}:{port}")

config = {"host": "localhost", "port": 5432, "timeout": 30}
connect(**config)  # connect(host="localhost", port=5432, timeout=30)
```

### 5.3 本プロジェクトでの使用例

```python
# shared/db_connection.py
config = get_db_config(schema)
conn = psycopg.connect(**config)  # 辞書を展開して渡す
```

### 5.4 可変長引数

```python
def func(*args, **kwargs):
    """
    *args: 位置引数をタプルとして受け取る
    **kwargs: キーワード引数を辞書として受け取る
    """
    print(args)    # (1, 2, 3)
    print(kwargs)  # {'name': 'Alice', 'age': 30}

func(1, 2, 3, name="Alice", age=30)
```

---

## 6. 内包表記

### 6.1 リスト内包表記

```python
# 従来の書き方
squares = []
for x in range(5):
    squares.append(x ** 2)

# リスト内包表記
squares = [x ** 2 for x in range(5)]  # [0, 1, 4, 9, 16]

# 条件付き
evens = [x for x in range(10) if x % 2 == 0]  # [0, 2, 4, 6, 8]
```

```java
// Java 相当
List<Integer> squares = IntStream.range(0, 5)
    .map(x -> x * x)
    .boxed()
    .collect(Collectors.toList());
```

### 6.2 辞書内包表記

```python
# キーと値のペアから辞書を作成
squares = {x: x ** 2 for x in range(5)}
# {0: 0, 1: 1, 2: 4, 3: 9, 4: 16}
```

### 6.3 本プロジェクトでの使用例

```python
# functions/company_batch.py
closed_ids = [row["id"] for row in cur.fetchall()]
```

---

## 7. プロパティ

Javaの getter/setter に相当しますが、より簡潔に書けます。

### 7.1 @property デコレータ

```python
class Circle:
    def __init__(self, radius):
        self._radius = radius

    @property
    def radius(self):
        """getter"""
        return self._radius

    @radius.setter
    def radius(self, value):
        """setter（バリデーション付き）"""
        if value < 0:
            raise ValueError("Radius cannot be negative")
        self._radius = value

    @property
    def area(self):
        """読み取り専用プロパティ"""
        return 3.14159 * self._radius ** 2

circle = Circle(5)
print(circle.radius)  # 5（getterが呼ばれる）
circle.radius = 10    # setterが呼ばれる
print(circle.area)    # 314.159（計算される）
```

```java
// Java 相当
public class Circle {
    private double radius;

    public double getRadius() { return radius; }
    public void setRadius(double value) {
        if (value < 0) throw new IllegalArgumentException();
        this.radius = value;
    }
    public double getArea() { return 3.14159 * radius * radius; }
}
```

---

## 8. 抽象クラス

### 8.1 ABC（Abstract Base Class）

```python
from abc import ABC, abstractmethod

class Animal(ABC):
    """抽象クラス（インスタンス化不可）"""

    @abstractmethod
    def speak(self):
        """サブクラスで実装必須"""
        pass

    def move(self):
        """通常のメソッド（継承される）"""
        print("Moving...")

class Dog(Animal):
    def speak(self):
        return "Woof!"

# animal = Animal()  # エラー！抽象クラスはインスタンス化不可
dog = Dog()
print(dog.speak())  # Woof!
```

```java
// Java 相当
public abstract class Animal {
    public abstract String speak();

    public void move() {
        System.out.println("Moving...");
    }
}
```

### 8.2 本プロジェクトでの使用例

```python
# shared/base_handler.py
class BaseHandler(ABC):
    @abstractmethod
    def handle(self, event, context):
        """サブクラスで実装必須"""
        pass
```

---

## 9. 型ヒント

Python 3.5以降で導入された型アノテーションです。**実行時には強制されません**が、IDEや型チェッカー（mypy）で活用されます。

### 9.1 基本的な型ヒント

```python
def greet(name: str) -> str:
    return f"Hello, {name}!"

def add(a: int, b: int) -> int:
    return a + b
```

### 9.2 複合型

```python
from typing import List, Dict, Optional, Any, Union

def process_items(items: List[str]) -> Dict[str, int]:
    return {item: len(item) for item in items}

def find_user(user_id: int) -> Optional[User]:
    """Userまたは None を返す"""
    ...

def handle(data: Union[str, bytes]) -> Any:
    """strまたはbytesを受け取り、何でも返す"""
    ...
```

### 9.3 本プロジェクトでの使用例

```python
# shared/base_handler.py
def __call__(self, event: dict, context: Any) -> dict:
    ...

@abstractmethod
def handle(self, event: dict, context: Any) -> dict:
    pass
```

---

## まとめ: Java → Python 対応表

| Java | Python | 備考 |
|------|--------|------|
| コンストラクタ | `__init__` | |
| `toString()` | `__str__` | |
| `equals()` | `__eq__` | |
| `hashCode()` | `__hash__` | |
| `Callable.call()` | `__call__` | インスタンスを関数として呼び出し |
| try-with-resources | `with` 文 | `__enter__`/`__exit__` |
| `Iterator` | `__iter__`/`__next__` | |
| アノテーション | デコレータ | 動作が異なる |
| `abstract` | `ABC` + `@abstractmethod` | |
| getter/setter | `@property` | |
| Stream | ジェネレータ / 内包表記 | |
| 型宣言 | 型ヒント | 実行時には強制されない |

---

## 参考リンク

- [Python 公式ドキュメント - データモデル](https://docs.python.org/ja/3/reference/datamodel.html)
- [Python 公式ドキュメント - デコレータ](https://docs.python.org/ja/3/glossary.html#term-decorator)
- [PEP 484 - 型ヒント](https://peps.python.org/pep-0484/)
