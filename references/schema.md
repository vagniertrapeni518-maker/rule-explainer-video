# 分镜 JSON 格式说明

一份分镜包含：meta、rules、source、output、field、meter、steps、outro。完整例子见 assets 目录下的 sample.json。

## meta 片头
| 字段 | 说明 |
| --- | --- |
| code | 项目编号，没有就写空字符串 |
| title | 项目名 |
| players | 参赛人数原文，例如“每队8人，4男4女” |
| total / female | 总人数 / 其中女生人数（整数，不知道写 0） |
| intro | 片头旁白 |
| theme | 主色：red、orange、yellow、green、teal、blue、purple、pink |

## rules 规则原文
字符串数组，逐条抄写图上的规则，去掉序号。画面右侧会显示当前这一条。

## source 原图
- image：项目页图片文件名，例如 "项目页.png"。图片必须已经复制到项目文件夹（规则视频\项目名）里，不能指向别处，也不能写 ..。
- photo_box：照片在整张图中的位置 [左, 上, 右, 下]，用 0–1 的小数。左必须小于右，上必须小于下。没有照片写 null，片头就不放照片。

## output 输出设置（可省略）
| 字段 | 默认 | 说明 |
| --- | --- | --- |
| layouts | ["h","v"] | h 横屏 1920×1080，v 竖屏 1080×1920 |
| music | true | 轻背景音乐，false 关闭 |
| music_volume | 0.10 | 背景音乐音量，0.05–0.2 |
| music_file | 无 | 可选，换成自己有版权的音乐文件。文件要先复制进项目文件夹，只写文件名 |
| voice | female | female 女声 / male 男声 / lively 活泼女声 / none 不配音只留字幕 |
| tts | 见 assets/settings.json | 配音方式：online 在线配音（失败时自动改用本地语音）/ local 只用本地系统语音，不联网。不写就用默认值 |
| rate | 自动 | 语速百分比，-30 到 60 的整数，如 10、-10 |
| max_seconds | 62 | 超过这个长度会自动加快语速 |
| person_scale | 1 | 人物大小倍数，0.6–1.8，1.2 表示再放大两成 |

## field 场地
坐标 x、y 取 0–100：x=0 在最左，y=0 在最上。建议写在 10–90。渲染器会自动把重叠的区域推开。

### zones 区域
{id, label, kind, shape, x, y, size, color, queue, anchor, enter}
- kind：start 起点 / source 取物点 / target 放置或投掷点 / finish 终点（人会进入或越过）/ area 普通区域 / point 途经点（只画一个小点）
- shape：circle 圆 / rect 方 / ring 环 / line 竖线（起跑线、终点线）
- size：区域直径占场地高度的百分比，一般 10–32
- queue：start 专用，同起点多个小组排队的方向 left / right / up / down
- anchor：center 固定在场地正中央；center_x 水平居中；center_y 垂直居中；free 不自动居中。规则里写了“中央、中间、中心”且提到该区域名字时，没写 anchor 也会自动居中。
- enter：true 表示人走到区域里面（默认停在区域边上）

### groups 小组
{id, label, zone, count, female, formation, color}
- count=1 就是单人；female 是组内女生数
- formation：cluster 围成一团 / row 横排（沿左右排开）/ column 纵队（沿上下排开）
- 多人一起前进的队形用 row

### props 道具
{id, label, role, shape, color, colors, count, at, size, arrangement, spread, legend}
- role：container 能装东西的容器 / tool 手持或共同使用的器材 / item 可计数的小物件 / obstacle 障碍 / marker 标记
- shape：ring 环 / circle 圆 / drum 鼓 / oval 椭圆 / box 箱 / ball 球 / baton 棒 / band 长条履带（毛毛虫类）/ rope 长绳 / flag 旗 / cone 锥桶 / pole 杆 / pillar 柱
- at：初始所在的区域 id 或小组 id。tool/container 的 at 写小组 id 表示一开始就拿着
- colors：多种颜色
- count：item 和 obstacle 的数量，必须是正整数
- size：道具大小，容器一般 10–16
- arrangement / spread：多个障碍时 scatter 散布、hline 横排、vline 竖排；spread 是排开的长度

## meter 计数计时
{ "counter": {"label":"进球","unit":"个","total":10} 或 null, "timer": true }
规则没有规定总数时，counter.total 不要写。

## steps 分步
{heading, narration, rule_index, actions, pace}
- heading：4–8 字标题
- narration：这一步的旁白
- rule_index：对应 rules 的第几条，从 0 开始
- pace：这一步的节奏，0.5–2.0。1 为正常，1.3 表示放慢三成，0.8 表示加快
- actions：动作数组，按旁白先后顺序写

## 动作积木
| op | 参数 | 效果 |
| --- | --- | --- |
| highlight | target, text | 高亮区域、小组或道具，弹出一句提示 |
| signal | text | 画面中央大字提示 |
| tag | who（数组或 "all"）, text | 给小组贴上一直显示的小标签 |
| hold | who, prop | 拿起 container/tool |
| release | who, prop, to（可省） | 放下 |
| move | who, to, via, path, around, obstacles | 移动到区域或 "home"。path=straight / slalom 绕 obstacles 蛇形 / around 绕 around 区域一圈 |
| carry | who, prop, to | 拿起并运过去 |
| pick | who, item, from, into（可省）, count | 从 from 取 item，放进 into 容器；不写 into 就拿在手里 |
| drop | who, item, to, count, score | 把 item 放到区域内，score=true 计数 |
| throw | who, item, to, count, score | 抛物线投掷 |
| handoff | from, to, prop（可省） | 接力交接。会自动回到起点，两人互换位置 |
| perform | who, style, prop, item, count, score, text | 原地动作。style：bounce 颠球 / jump 跳 / wave 波浪起伏 / shake 晃动 / pull 拉。count 是次数，score=true 时计入计数器 |
| timer | state（start / stop） | 计时开始或结束 |
| count | delta | 直接加减计数 |
| done | who | 标记完成，变淡 |
| repeat | each, actions | 依次对每个小组重复；$cur 是当前小组，$next 是下一个，最后一个小组跳过含 $next 的动作。$cur、$next 只能写在带 each 的 repeat 里面。同一组重复时把 each 换成 times（1–30 的整数），这时不能用 $cur、$next |
| parallel | actions: [[动作...],[动作...]] | 多路同时进行 |

每个顶层动作还可以加：
- w：相对时长，2 表示比普通动作长一倍
- cue：这一步旁白里的几个字。说这几个字时这个动作开始，前面的动作会在那之前做完。用于精确对齐画面和旁白。

渲染器会自动让每一步的动作在旁白结束前完成。旁白里出现“全部、都放入、完成、结束”这类结果说法，或者说出最终总数时，这一步的最后一次放置和计数达标会在这句结果字幕出现之前完成；之后才出现“停表”“结果提示”。
所以描述结果的话请放在这一步旁白的后半段，前面先讲过程。如果结果说法写在开头，渲染器会把这段旁白往后推迟，让动作先做完。即使给动作加了 cue，也会优先保证这个先后顺序。
每一步展开后最多 240 个动作，整片最多 600 个。次数很多时，可以把多次搬运合并成一次并加大 count。

## outro 片尾
ranking 排名规则一句话；points 2–3 条要点；narration 片尾旁白。
