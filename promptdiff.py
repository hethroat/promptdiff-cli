'''Semantic line diff for prompt revisions.'''
from __future__ import annotations

import argparse
import difflib
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Sequence

CONSTRAINT_WORDS = frozenset({
    'must',
    'never',
    'always',
    'required',
    'require',
    'ensure',
    'avoid',
    'only',
    'exactly',
})

CONSTRAINT_PHRASES = (
    'do not',
    'cannot',
    'without',
    'at least',
    'at most',
    'no more than',
)


def normalize(line: str) -> str:
    return ' '.join(line.strip().split()).lower()


def is_constraint(line: str) -> bool:
    normalized = normalize(line)
    tokens = set(normalized.replace('.', ' ').replace(',', ' ').replace(';', ' ').split())
    if tokens & CONSTRAINT_WORDS:
        return True
    return any(phrase in normalized for phrase in CONSTRAINT_PHRASES)


@dataclass(frozen=True)
class LineChange:
    kind: str
    old_line_no: Optional[int]
    new_line_no: Optional[int]
    old_text: Optional[str]
    new_text: Optional[str]
    old_constraint: bool = False
    new_constraint: bool = False

    def as_dict(self) -> dict[str, object]:
        return {
            'kind': self.kind,
            'old_line_no': self.old_line_no,
            'new_line_no': self.new_line_no,
            'old_text': self.old_text,
            'new_text': self.new_text,
            'old_constraint': self.old_constraint,
            'new_constraint': self.new_constraint,
        }


@dataclass(frozen=True)
class DiffReport:
    old_path: str
    new_path: str
    changes: tuple[LineChange, ...]

    @property
    def removed_constraints(self) -> tuple[LineChange, ...]:
        return tuple(
            change
            for change in self.changes
            if change.old_constraint and not change.new_constraint
        )

    @property
    def added_constraints(self) -> tuple[LineChange, ...]:
        return tuple(
            change
            for change in self.changes
            if change.new_constraint and not change.old_constraint
        )

    @property
    def has_changes(self) -> bool:
        return bool(self.changes)

    def as_dict(self) -> dict[str, object]:
        return {
            'old_path': self.old_path,
            'new_path': self.new_path,
            'has_changes': self.has_changes,
            'changes': [change.as_dict() for change in self.changes],
            'removed_constraints': [change.as_dict() for change in self.removed_constraints],
            'added_constraints': [change.as_dict() for change in self.added_constraints],
        }


def _line_change(
    kind: str,
    old_line_no: Optional[int],
    new_line_no: Optional[int],
    old_text: Optional[str],
    new_text: Optional[str],
) -> LineChange:
    return LineChange(
        kind=kind,
        old_line_no=old_line_no,
        new_line_no=new_line_no,
        old_text=old_text,
        new_text=new_text,
        old_constraint=is_constraint(old_text) if old_text is not None else False,
        new_constraint=is_constraint(new_text) if new_text is not None else False,
    )


def diff_lines(old_lines: Sequence[str], new_lines: Sequence[str]) -> tuple[LineChange, ...]:
    old_norm = [normalize(line) for line in old_lines]
    new_norm = [normalize(line) for line in new_lines]
    matcher = difflib.SequenceMatcher(a=old_norm, b=new_norm, autojunk=False)
    changes: list[LineChange] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == 'equal':
            continue
        if tag == 'replace':
            paired = min(i2 - i1, j2 - j1)
            for offset in range(paired):
                changes.append(_line_change('changed', i1 + offset + 1, j1 + offset + 1, old_lines[i1 + offset], new_lines[j1 + offset]))
            for offset in range(paired, i2 - i1):
                changes.append(_line_change('removed', i1 + offset + 1, None, old_lines[i1 + offset], None))
            for offset in range(paired, j2 - j1):
                changes.append(_line_change('added', None, j1 + offset + 1, None, new_lines[j1 + offset]))
        elif tag == 'delete':
            for offset in range(i2 - i1):
                changes.append(_line_change('removed', i1 + offset + 1, None, old_lines[i1 + offset], None))
        elif tag == 'insert':
            for offset in range(j2 - j1):
                changes.append(_line_change('added', None, j1 + offset + 1, None, new_lines[j1 + offset]))
    return tuple(changes)


def diff_texts(old_text: str, new_text: str, old_path: str = 'old', new_path: str = 'new') -> DiffReport:
    return DiffReport(old_path, new_path, diff_lines(old_text.splitlines(), new_text.splitlines()))


def read_revision(path: Path) -> str:
    return path.read_text(encoding='utf-8')


def _format_change(change: LineChange) -> list[str]:
    if change.kind == 'removed':
        return [f'- {change.old_line_no}: {change.old_text}']
    if change.kind == 'added':
        return [f'+ {change.new_line_no}: {change.new_text}']
    return [
        f'- {change.old_line_no}: {change.old_text}',
        f'+ {change.new_line_no}: {change.new_text}',
    ]


def format_report(report: DiffReport) -> str:
    lines = [f'--- {report.old_path}', f'+++ {report.new_path}']
    if not report.changes:
        lines.append('No semantic line changes.')
    else:
        for change in report.changes:
            lines.extend(_format_change(change))
    lines.append('')
    if report.removed_constraints:
        lines.append('Removed constraints:')
        for change in report.removed_constraints:
            text = change.old_text or change.new_text or ''
            line_no = change.old_line_no if change.old_line_no is not None else change.new_line_no
            lines.append(f'- line {line_no}: {text}')
    else:
        lines.append('Removed constraints: none')
    if report.added_constraints:
        lines.append('Added constraints:')
        for change in report.added_constraints:
            text = change.new_text or change.old_text or ''
            line_no = change.new_line_no if change.new_line_no is not None else change.old_line_no
            lines.append(f'+ line {line_no}: {text}')
    return chr(10).join(lines) + chr(10)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='promptdiff',
        description='Show semantic line diffs between prompt revisions and flag removed constraints.',
    )
    parser.add_argument('old', type=Path, help='Path to the older prompt revision.')
    parser.add_argument('new', type=Path, help='Path to the newer prompt revision.')
    parser.add_argument('--json', action='store_true', help='Emit the full report as JSON.')
    parser.add_argument('--fail-on-removed', action='store_true', help='Exit 1 when a constraint line disappears.')
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        old_text = read_revision(args.old)
        new_text = read_revision(args.new)
    except OSError as exc:
        print(f'promptdiff: {exc}', file=sys.stderr)
        return 2
    report = diff_texts(old_text, new_text, str(args.old), str(args.new))
    if args.json:
        print(json.dumps(report.as_dict(), indent=2))
    else:
        print(format_report(report), end='')
    if args.fail_on_removed and report.removed_constraints:
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
