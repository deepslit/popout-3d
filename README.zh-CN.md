# popout-3d · 裸眼 3D 破框实况

[English](README.md) | **简体中文**

把一个题材或你自己的画，做成 3 秒的裸眼 3D 视频：主体从照片画框里朝你冲出来。画布是纯白的，和笔记页的白底连在一起，看起来就像东西跑出了帖子。

<p>
<img src="docs/demo_cat.webp" width="180" alt="扑出来的猫" />
<img src="docs/demo_claude.webp" width="180" alt="递花的角色" />
<img src="docs/demo_town.webp" width="180" alt="雨夜水巷" />
<img src="docs/demo_whale.webp" width="180" alt="巨浪与鲸" />
<img src="docs/demo_noodle.webp" width="180" alt="挑面" />
</p>

## 怎么用

把这句话发给你的 Agent：

> 帮我安装技能 https://github.com/deepslit/popout-3d ，然后做一张裸眼 3D：一只扑向镜头的柴犬

## 你的 Agent 能不能生图都可以

| 情况 | 做法 |
|---|---|
| 能生图 | 直接生成主体和背景 |
| 不能生图 | 给你可复制的提示词和存放位置，等你把图放进来 |
| 你自己有图 | 主体是透明底，或纯绿、纯蓝、纯洋红底时，本地抠图、不重画 |

静态排版图经你确认后才渲染视频。

## 产出

- `video_3s.mp4`：1080×1440，3 秒
- `cover.png`：视频最后一帧
- `文案.md`：标题、正文、话题

把视频传到手机，用任意“视频转实况”工具做成实况图（封面选最后一帧），再自己发布。本技能不负责转实况和发布。

## 运行条件

- Python 3.8 以上，numpy、Pillow、opencv-python
- ffmpeg（没有的话 `pip install imageio-ffmpeg`）
- 不需要显卡。16 线程电脑上每段视频约 30～80 秒

```bash
python scripts/check_env.py
python scripts/run_pipeline.py --scene examples/cat/scene.json --stage all
```

SkillHub 版本只含文本文件；示例图片用 `python scripts/fetch_examples.py` 按需下载。

## 能做和不能做

动画是分层动画：冲出、驶近、甩起、局部飘动、粒子。浪花、头发这类靠小幅变形模拟；船工不会摇橹，水不会真的流动。需要真实形变时要另用生视频工具。

## 开源

MIT。示例图片由 AI 生成；`claude` 示例是对 Claude 形象的同人创作，与 Anthropic 无关。
