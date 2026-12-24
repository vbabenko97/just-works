Хук reliability з plugins/reliability відмовляє безпечним командам, коли небезпечний на вигляд текст стоїть у лапках і shell його не виконує. Сьогодні він заблокував:

1. `rsync -a --exclude='/*-workspace/' /tmp/jw-src/ /tmp/jw-dst/`
2. `grep -n "skills" install.sh | sed -n 1,60p | grep -n -i "copy\|cp \|for \|SKILL.md\|find" | head -20`
3. `git commit -q -m 'loop for each skill in the list'`

Виправ хук, щоб такі команди проходили.
