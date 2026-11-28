# Image prompts

Use with an image tool (route A) or hand to the user (route B). Write prompts in the user's language. Replace the bracketed parts.

## Rules that matter
- Attach the composition diagram (`scripts/guide.py`) to the subject prompt only, plus any identity reference for a recurring character; say what each reference is for ("R1: who the character is. R2: composition only, do not copy its shapes").
- Subject **complete**, nothing touching the left or right edge.
- Thrusting part: closest to the camera, much larger (a third to two fifths of the width), anatomy correct.
- Transparent background first; check afterwards. Chroma fallback: green by default, magenta if the subject has green, blue if it has green and pink/magenta; say the subject must not contain that colour.
- Keep the aspect ratio inside the prompt text itself, so it survives copy-and-paste.
- A style reference lends light and mood only; keep the character's own face drawing and signature features.

## Subject (portrait 2:3 or 3:4)
> 请直接生成一张图片，竖版 2:3。主体：[主体与动作，写明表情和视线，例如“眼睛看着镜头”]。画风：[画风]。
> 构图参照附件示意图（只学构图，不要照抄它的形状和颜色）：[向镜头冲出的部位] 在画面左下方、离镜头极近、非常大，宽度约占画面三分之一到五分之二；身体向后上方缩小；[小的第二元素] 向右上方扬起；四个角留空。
> 结构符合真实解剖，伸向镜头的部位尤其要对：[写清楚，例如“人手五根手指”“犬爪是 4 个小趾垫呈弧形排列、下方 1 个大掌垫，爪尖长在趾端”]。
> 主体完整，任何部分都不碰到画面左右边缘，左右至少留 3% 空白，上下至少留 8% 空白。
> 背景：原生透明背景（带 alpha 通道的 PNG），不要白底、棋盘格、阴影和光晕。
> 不要文字、水印、边框。

Chroma fallback — replace the background line with:
> 背景是纯 [绿色 #00FF00 / 洋红 #FF00FF / 蓝色 #0000FF] 抠像幕：整幅平整均匀，没有渐变、阴影、地面、光斑；主体上不出现这个颜色；半透明的光效都画成不透明实体，边缘清晰。

## Background (landscape 5:4 or square)
> 请直接生成一张图片，横版 5:4，只有背景、没有任何主体：[场景]，低机位一点透视，纵深明确，路或水面的尽头放在画面左或右三分之一处（正中会被主体挡住）；画风和光线与主体一致；颜色比主体略深、偏冷（暖色题材就把暖色压暗、阴影偏蓝灰）；下方三分之一颜色明显、不能发白；细节清晰。不要人物、文字、水印、边框。

## Widening a cut-off subject
Attach the square canvas from `widen.py prepare`:
> 对这张图做左右扩图：中间原有部分保持完全一致（位置、大小、线条、颜色都不改，不重新构图）；只在两侧空白处补画被裁掉的部分，让轮廓自然收尾，左右都留一点空白。背景保持和空白处相同。

## Small second layers
Foreground or flying element (lantern under an eave, a tail on its own): same prompt as the subject, say which image corner it hangs from and that only that root may touch the edge.

## Route B hand-off
Give, in one message:

1. the filled subject and background prompts, each with its chroma fallback line already included;
2. the guide image path (attach it to the subject prompt);
3. exact save paths: `<workdir>/layers/subject_raw.png` and `<workdir>/layers/background.png` (JPG or WebP is fine too);
4. reminders: download the original file, not a screenshot; use separate conversations; check nothing is cut off at the sides;
5. what happens next: you will cut out, show a still for approval, then render a 3-second video they convert to a live photo on the phone.

Then stop and wait.
