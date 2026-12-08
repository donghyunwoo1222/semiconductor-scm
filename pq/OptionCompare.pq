// 결과 표 OptionCompare(계약서 7장): OptionBase에서 열 10개를 이 순서로 고른다. 계산은 OptionBase에서 끝난다.
Table.SelectColumns(OptionBase, {"OptionID", "EventID", "PartID", "OptionType", "CoversShortfall", "DelayDays", "MarginDays", "AddCost", "TotalCost", "Badge"})
