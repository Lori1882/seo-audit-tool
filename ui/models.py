from __future__ import annotations

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt


class SimpleTableModel(QAbstractTableModel):
    def __init__(self, headers: list[str]) -> None:
        super().__init__()
        self.headers = headers
        self.rows: list[list] = []

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self.headers)

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole):
        if not index.isValid() or role != Qt.DisplayRole:
            return None
        value = self.rows[index.row()][index.column()]
        if isinstance(value, str) and len(value) > 96:
            return f"{value[:93]}..."
        return value

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.DisplayRole):  # noqa: N802
        if role == Qt.DisplayRole and orientation == Qt.Horizontal:
            return self.headers[section]
        return None

    def reset_rows(self) -> None:
        self.beginResetModel()
        self.rows = []
        self.endResetModel()

    def add_batch(self, batch: list[list]) -> None:
        if not batch:
            return
        start = len(self.rows)
        end = start + len(batch) - 1
        self.beginInsertRows(QModelIndex(), start, end)
        self.rows.extend(batch)
        self.endInsertRows()
