# ============================ 変数 =============================
# Pythonのパッケージおよび仮想環境まわりを管理するツール。pipの10~100倍速い。
UV		:= uv
RUN		:= $(UV) run

# venvの場所
VENV	:= .venv

# 実行するメインスクリプト
MAIN	:= fly_in.py

# 使うマップ。?= は未定義時のみ代入 → make run MAP=... で上書き可
MAP		?= maps/easy/01_linear_path.txt

# fly_in.py に渡す追加のオプション。例: make run OPTIONS=--capacity-info
OPTIONS		?=

# flake8用のフラグ（$(VENV) の中まで走査しないように除外する。
# --exclude ではなく --extend-exclude を使い、既定の除外（.git など）を残す）
FLAKE8_FLAG	:= --extend-exclude=$(VENV)

# mypy用のフラグ
MYPY_FLAG	:= \
			--warn-return-any \
			--warn-unused-ignores \
			--ignore-missing-imports \
			--disallow-untyped-defs \
			--check-untyped-defs

# 引数なしの make が実行する内容を指定
.DEFAULT_GOAL := usage

# 同名ファイルがディレクトリに存在しても構わずmakeルール実行させるための宣言
.PHONY: usage install run debug lint lint-strict clean


# =========================== ルール ============================
# 引数なしの make の場合に使い方を表示
usage:
	@echo "使い方："
	@echo ""
	@echo "make install				　依存関係をインストールを実施"
	@echo "make run MAP=[マップファイル]		　シミュレーションを実行"
	@echo "make run OPTIONS=--capacity-info	　容量の使用状況も表示して実行"
	@echo "make debug				　pdb でデバッグを実行"
	@echo "make lint				　flake8 + mypy を実行"
	@echo "make lint-strict			　flake8 + mypy --strict を実行"
	@echo "make clean				　__pycache__, .mypy_cache 等の削除"

# 依存関係のインストールを実施
install:
	$(UV) sync

# シミュレーションを実行
run:
	$(RUN) python3 $(MAIN) $(OPTIONS) $(MAP)

# pdb でデバッグを実行
debug:
	$(RUN) python3 -m pdb $(MAIN) $(OPTIONS) $(MAP)

# flake8 + mypy を実行
lint:
	$(RUN) flake8 . $(FLAKE8_FLAG)
	$(RUN) mypy . $(MYPY_FLAG)

# flake8 + mypy --strict を実行
lint-strict:
	$(RUN) flake8 . $(FLAKE8_FLAG)
	$(RUN) mypy . $(MYPY_FLAG) --strict

# __pycache__, .mypy_cache 等の削除
clean:
	rm -rf __pycache__ .mypy_cache uv.lock
