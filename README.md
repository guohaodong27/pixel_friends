# 像素朋友 🐾 (Pixel Friends)

> 项目名：**像素朋友**（Pixel Friends，包名 `console_pet`）

一只住在**终端提示符**和**桌面**上的像素小宠物，靠你写代码消耗的 LLM token（cc-switch 用量）长大。它会聊天、变异、过节、探险、交朋友，有自己的性格和小情绪。

## 特性
- **像素形象**：与 pokemon-colorscripts 同款半块真彩渲染。由“外观基因”程序化绘制，进化/变异保持形象连续。
- **孵化**：`pet hatch -d "奶油色垂耳兔，眼睛亮晶晶"` 或 `pet hatch -p 照片.jpg`——LLM 根据描述/照片设计配色、耳型、眼型、尾巴、花纹和名字。
- **发育**：后台守护进程读取 `~/.cc-switch/cc-switch.db` 的每日用量 → 能量 → 等级；蛋 → 幼年体 → 成长体 → 成熟体 → 完全体。
- **随机变异 + 预兆**：先出现“后背痒痒的，好像有什么要鼓出来了…”这类预兆，30~90 分钟后真正长出小翅膀/角/光环/星星印记/蓬蓬尾…
- **提示符**：像 git 状态一样显示 `🐾团子·Lv3·😸`，有预兆时 `❗`、有留言时 `💬n`；precmd 自动显示宠物的主动留言。
- **聊天**：`pet_chat 你好呀` 一次性对话；`pet_chat -c` 连续对话。LLM 走本地 `claude` CLI，离线时退化为内置口癖。
- **生活**：随机“串门/游玩/虚拟朋友/自己的想法/装扮解锁”，会主动说话，桌面气泡与控制台同步。
- **桌面宠物**：透明无边框置顶小窗，**原生 Wayland**（KDE 实测）与 **Windows**（分层透明窗，已实测验收）。
  - **真置顶（悬浮窗设计，失焦/全屏仍浮于最上）**：用 **系统 PySide6 + wlr-layer-shell overlay 层**
    （`scripts/pet-desktop-wayland` 启动器，`libpethelper.so` 经 KDE LayerShellQt 设 overlay）。
    `pet-desktop` 在 Wayland+系统PySide6 下自动走此路线。需 `sudo pacman -S pyside6`（bundled Qt 与系统 layer-shell 插件 ABI 不兼容）。
    宠物是悬浮 overlay 而非普通窗口（无窗口概念），**任务栏托盘图标**（QSystemTrayIcon 爪印 Logo）控制显示/隐藏/领养/3D/退出。
    启动时自动把托盘 SNI 加入 KDE 系统托盘 extraItems 并刷新 plasma，使图标**常驻可见**（不被隐藏）。
    气泡**合并进宠物窗口**（同一 layer 表面内子部件，宠物左侧）——彻底解决 Wayland 独立窗口无法定位导致的"气泡跑左上角"；
    卡片向右下堆叠露边缘 + 🐾爪印 + 尾巴指向宠物。
    layer-shell 悬浮层**豁免 KDE"非激活变灰/降饱和"效果**——失焦不变灰（无需改 KDE 设置）。
- **3D 预览**：普通窗口（带系统标题栏─▢✕）+ ✕关闭按钮（启动时清除继承的 layer-shell 环境）；
  **真 3D 体素建模**（`voxel_model.py`，从基因程序化构建）：身体椭球、耳朵竖起、翅膀向后伸展、尾巴、
  前脸眼睛/腮红/嘴、脚、变异/装扮等独立 3D 部件 + **环境光遮蔽 AO** + 定向光照，可 360° 旋转看各面，非 2D 挤出。
  - 不抢焦点：规则 `acceptfocus=false`(初始应用) + `fsplevel=3` + Qt `WindowDoesNotAcceptFocus`。
  - 备注：曾尝试 wlr-layer-shell（KWin 6.8 支持），但 PySide6 bundled Qt 与系统 layer-shell 插件
    ABI 不兼容（窗口不渲染）；改用 KWin 规则方案，无需 root。`scripts/layer_helper.cpp` 留作系统 PySide6 备选。
  - 交互：悬停宠物出对话按钮；有话说出气泡；悬停按钮出快捷回应；点击按钮直接输入。
  - **气泡样式**：复制图标式卡片层叠——前泡显示文字，后层只露边缘表示有多条（不显下层文字）；
    带尾巴+🐾爪印标识是宠物说的话；位置**自适应宠物左右侧**（宠物靠屏幕右→气泡在左，反之在右），拖动后跟随。
  - **拖动**：Wayland 用 `QWindow.startSystemMove()`（合成器拖动）；sprite/name 设 `WA_TransparentForMouseEvents`
    让鼠标穿透到窗口（否则 QLabel 拦截事件无法拖动）；按按下/释放位置差区分点击（钉住）与拖动。
  - 注：KWin 规则存于 `~/.config/kwinrulesrc`；X11 会话自动回退xcb。默认只显示**名字·等级**；**鼠标悬停**才出现聊天窗（快捷回复+输入框），移开自动收起，点击可钉住。
- **对话活动**：跟宠物说"去休息/看电视/玩游戏/回房间"，它会保持对应静态场景（盖被休息/看小电视/拿手柄/回床睡觉）；说"回来/陪我"叫回。`pet activity rest|tv|game|room|off` 也可手动设定。
- **等待动画**：LLM 生成回复时，宠物播放预置"回房间"动画（回床盖被打盹）+ 气泡"（回房间等你一会儿…）"，填补等待时间。
- **动作系统**：17 种动作，"动画导演"按心情加权播放，**安静陪伴为主**——idle 主导且久持（20~40帧），跳跃类极少，避免吸引注意力；小情绪通过行为流露（困了打盹、想你时趴着、赌气背身）。右键→动画可切换 **活泼 / 安静 / 静态保持**。
- **💬 气泡提示**：有话说时宠物头顶出现 `💬n` 小气泡吸引查看，悬停才展开对话。
- **聊天 UI**：宠物上方堆叠多个美观小气泡（每条一个消息、轻微层叠重叠）；宠物一次可自然连发 1~2 条气泡说明同一件事。输入是 **💬 图标按钮**——悬停图标弹出快捷回复（点击直发），点击图标展开输入框。气泡按内容定高，完整显示不裁切。
- **情感色彩与冷落**：对话语气随情绪/性格变化；久被冷落（>36h 想念、>96h 委屈）→ 更多负面动作（趴着/背身/委屈）与带情感的对话/快捷选项（撒娇、埋怨、求关注）；关爱后恢复。
- **心情隐藏**：心情不显示在提示符/名字/状态里，只能通过对话感受；宠物也不会直说"我很开心/难过"，而是用语气、小动作、口是心非流露（"哼，才没有特别高兴啦……"）。
- **新留言不打扰**：桌面不主动弹窗，名字旁出现 💬 并轻轻挥手，悬停时才看内容。

## 安装

### 直接下载（推荐）
到 [Releases](https://github.com/guohaodong27/pixel_friends/releases) 下载：
- **Windows**：`PixelFriends-<版本>-Setup.exe` 安装器（双击安装、开始菜单启动，可选开机自启/加 PATH），
  或 `PixelFriends-<版本>-portable.zip` 便携版（解压双击 `pf-desktop.exe`）
- **Arch Linux**：`pixel-friends-<版本>-1-x86_64.pkg.tar.zst`（`sudo pacman -U <文件>`）

装好后 `pf setup` 配置 LLM（或编辑数据目录 config.json 的 llm 段），`pf hatch -d "描述"` 孵化，
`pf daemon start` + `pf-desktop` 开玩。数据全平台统一在 `~/.console_pet`（Win 即 `C:\Users\<你>\.console_pet`）。

### Linux（KDE Wayland 完整体验）
```bash
cd ~/huawei/console_pet
uv tool install -e ".[desktop]"     # 安装 pet / pet_chat / pet-daemon / pet-desktop
pet hatch -d "想要什么样的宠物"      # 或 pet hatch -p 照片路径 --now
pet daemon start                    # 后台喂养/生活循环
pet init --install                  # 接入 zsh 提示符（追加到 ~/.zshrc）
pet-desktop                         # 桌面宠物
```

### Windows（10/11，已实测验收）
```powershell
git clone git@github.com:guohaodong27/pixel_friends.git ; cd pixel_friends
python -m venv .venv ; .venv\Scripts\Activate.ps1
pip install -e ".[desktop]"         # PySide6 走 pip，无需系统 Qt（国内可加 -i https://pypi.tuna.tsinghua.edu.cn/simple）
pf hatch -d "想要什么样的宠物"       # 或迁移旧数据：把数据目录放到 ~/.console_pet 后跳过孵化
pf daemon start                     # 后台喂养/生活循环
pf-desktop                          # 桌面宠物（托盘图标控制显示/隐藏/领养/3D/退出）
pf init --install                   # 接入 PowerShell 提示符（追加到 $PROFILE.CurrentUserAllHosts）
```
- 安装版命令：`pf` / `pf-desktop` / `pf-chat`（`pf_chat` 别名自 v0.1.2 起；旧包可用 `pf chat`）。
- 数据目录：`~/.console_pet` 全平台统一（`PET_HOME` 可覆盖；旧版平台路径首次运行自动迁移）；cc-switch 用量库自动探测
  `%APPDATA%\cc-switch\` 与 `~\.cc-switch\`。
- 桌面体验与 Linux 对齐：全屏透明分层窗 + 真置顶 + 点击穿透 + 不抢焦点（打字时临时解除）+ 单实例 + 托盘。
- PowerShell 提示符需要执行策略允许脚本：`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`。
- LLM 配置写 `~/.console_pet/config.json` 的 `llm` 段（protocol/base_url/api_key/model）；
  密钥不进仓库。离线/网关失败自动降级内置口癖。
```powershell
pf status ; pf_chat "你好呀" ; pf daemon stop   # 日常命令与 Linux 一致（pf = pet 别名）
```

## 使用

### 获得第一只宠物
```bash
pf hatch -d "奶油色垂耳兔，眼睛亮晶晶"   # LLM 按描述设计外观/名字
pf hatch -p 照片.jpg --now               # 按照片设计，跳过蛋阶段立即孵化
pf adopt                                 # 或去领养中心跟店员对话领养（桌面 🏠 按钮同）
pf daemon start                          # 后台守护：靠 cc-switch 用量喂养、生活、留言
pf-desktop                               # 桌面宠物（Windows：开始菜单"像素朋友"或安装目录 pf-desktop.exe）
```
不配 LLM 也能孵化/陪伴（离线口癖），但外观设计与聊天会更受限。

### 桌面交互
| 操作 | 效果 |
|---|---|
| 悬停宠物 | 出现聊天按钮+气泡；移开 600ms 自动收起 |
| 点击聊天按钮 | 展开输入框直接打字，回车发送 |
| 悬停气泡 | 快捷回复盒（预生成树，点击零等待零 LLM 调用） |
| 来回摇晃气泡 | "扔掉"前卡看下一条消息；最后一条扔完直接消失 |
| 拖动宠物 | 自由移动，位置记忆 |
| 点击宠物（非拖动） | 钉住/收起气泡 |
| 右键宠物 | 小菜单：摸摸头/3D 预览/特写/视角/动画/装扮… |
| 托盘图标 | 显示/隐藏、领养中心、3D 预览、退出 |

- 安静陪伴为主：idle 主导、极少跳跃；深夜睡觉；等 LLM 时"回房间"打盹。
- 新留言不弹窗：名字旁出现 💬 并轻轻挥手，悬停才看内容。

### 终端使用
```bash
pf_chat "你好呀"          # 一次性聊天
pf_chat -c                # 连续对话（/exit 退出）
pf status / pf show       # 状态 / 像素画
pf diary / pf friends     # 日记 / 朋友
pf init --install         # 接入 shell 提示符（Linux zsh / Windows PowerShell）
```
接入后提示符显示 `🐾名字·Lv3`、未读留言 💬n、变异预兆 ❗；每次回提示符自动展示未读留言。

### 成长与生活
- 能量来自 cc-switch 每日 LLM 用量 (输入+输出+0.1×缓存)/1000；聊天/玩耍也给少量。
- 蛋→幼年体→成长体→成熟体→完全体；随机变异先有预兆（"后背痒痒的…"）再成真。
- 它会出门探险、交朋友、收纪念品、过节，有自己的情绪和分级记忆——多陪它聊天，它会记住你。

## 配置 LLM
宠物的聊天/外观设计/变异等走 LLM；**安装包不含密钥**，需自行配置（配置文件 `~/.console_pet/config.json`）。

### 方式一：交互式向导（推荐）
```bash
pf setup
```
按提示选协议 → Base URL → API Key（不回显）→ 模型名 → 自动连通性测试。

### 方式二：一条命令
```bash
pf setup --protocol responses --base-url "https://你的网关/v1" --api-key "你的key" --model "模型名"
```

### 方式三：直接编辑 config.json
```json
{
  "llm": {
    "protocol": "responses",
    "base_url": "https://你的网关/v1",
    "api_key": "你的key",
    "model": "模型名",
    "vision": true,
    "timeout": 90
  }
}
```

### 协议选择
| protocol | 端点 | 适用 |
|---|---|---|
| `responses` | `POST {base_url}/responses` | OpenAI Responses API 网关 |
| `openai` | `POST {base_url}/chat/completions` | OpenAI 兼容网关 |
| `anthropic` | `POST {base_url}/messages` | Anthropic 兼容 |
| `claude-cli` | 本地 `claude` 命令 | 已装 Claude CLI |
| `none` | 不联网 | 完全离线口癖 |

### 验证与管理
```bash
pf llm show     # 查看配置（key 掩码，仅首尾 4 位）
pf llm test     # 连通性测试
pf llm models   # 拉模型列表
```
- key 支持 `env:变量名` 写法（从环境变量读，不落盘）；配置文件权限自动 600。
- **网关慢/失败是正常路径**：宠物静默降级内置口癖，不会"死"；等待时播"回房间"动画。
- 密钥不进 git 仓库、不进安装包；分享截图/日志时勿贴 config.json。

## 领养中心（大型店面场景）
桌面"🏠 去领养中心"打开像素店面：招牌/条纹遮阳棚/橱窗小动物/店员。
- **悬停店员** → 显示对话气泡（借用宠物对话机制）。
- 描述想养的宠物：文字 + **📷 相机上传**（文件管理器选图）+ 图文结合。
- 店员介绍**物种信息 + 像素预览**：物种以现实原型 + 童话/科幻风格命名（如"薄荷星绒龙"），
  附遥远行星设定（"来自很远的行星，那里总有爱它的主人，请好好善待"）。
- **🔄 换一个**：每日随机 3~5 次更换限额，用完店长"要去进货，明天再来"。
- `pet adopt` 终端版仍可对话领养。

## 领养中心（初始化）
```bash
pet adopt              # 终端领养中心：跟店员小领对话，描述或 /photo <路径> 上传照片
                       # /done 生成预览 → 可输入修改意见微调 → 回车确认领养
```
桌面端无宠物时显示 **🏠 去领养中心** 按钮，打开领养窗口：店员对话 + 📷上传照片 + ✨生成预览 + 🏠领养它。
店员（`clerk.py`）会追问毛色/耳朵/性格等细节，系统据此设计外观基因与名字，预览满意后领养回家。

## LLM 接入（P1）
```bash
pet setup                      # 交互向导：协议/url/key/模型 + 连通测试
pet setup --protocol responses --base-url https://…/v1 --api-key KEY --model MODEL
pet llm show                   # 查看配置（key 打码）
pet llm test                   # 连通测试
pet llm models                 # 列出网关可用模型
```
支持协议：`responses`(OpenAI Responses API) / `openai`(chat) / `anthropic` / `claude-cli` / `none`。
key 存于 config.json（权限 600），支持 `env:VAR` 引用；照片孵化走视觉接口。

## 虚拟地址与多宠物（P2）
```bash
pet community new              # 创建社区密钥（口令）
pet address                    # 显示当前宠物家地址（探测网卡→生成）
pet invite                     # 生成邀请口令（地址即口令，含密钥）
pet resolve <地址>             # 持密钥反解 IP/前缀/窝名
pet peephole <口令> --knocker 名字   # 猫眼验证卡
pet list / pet switch <名字|id>      # 多宠物管理
pet greetings [add|edit|rm|reset|pick]  # 打招呼语（预置+可编辑）
```
地址是"探测网络+社区密钥"的纯函数，无全局字典；同子网网络词共享；词数随前缀变化（/24→4词，/23→5词）。
每只宠物独立存档于 `pets/<pet_id>/`，守护进程照顾所有宠物。

## 情绪 / 性格 / 需求（P3）
```bash
pet wish        # 查看宠物当前的小需求
pet yes / pet no  # 答应 / 拒绝（桌面悬停也有 答应/拒绝 按钮）
```
- 三层模型：情绪(快) → 需求槽(陪伴/探索/零食/装扮/安全感,随时间衰减) → 性格(活泼/黏人/好奇/倔强/温柔,经验累积)。
- 需求槽低时宠物会提出可爱又古怪的小请求（≤2条/天，冷却6h）；拒绝→短期赌气/委屈+愉悦度下降，
  同类累计被拒≥3次→性格永久漂移（黏人↓倔强↑）。护栏：每次拒绝最多抱怨一句、自然恢复，绝不纠缠。
- 心情依旧隐藏：不显示标签，靠动作（赌气背身/委屈趴着）与对话语气流露；`pet status` 可看性格条/需求槽。

## 内网发现 / 串门 / NPC（P4，opt-in）
```bash
# 开启：config.json 设 network.enable=true（默认关，仅链路本地）
pet nearby                 # 发现同社区的其他宠物
pet knock <邀请口令>        # 敲门（附打招呼语）
pet peephole               # 猫眼收件箱：谁在敲门
pet door open N / close N  # 开门(加好友) / 婉拒
pet visit <家地址> --message "我来玩啦"   # HTTP 串门，双方 LLM 对话
pet outing                 # 随机出门事件（原 pet visit 改名）
```
**网友（AI 托管虚拟宠物）**：
- 地址用**虚拟界域空间**（首段≥256，如"缓存群岛/梦境群岛"），**永不解析到真实 IP**，绝不出现在用户真实网段。
- **同城网友**共享城市段词（模拟"在一个城市"）；远网友不同城。`pet friends` 标记 `[网友·同城]`/`[网友]`，区别于 `[真实宠物]`。
- `pet resolve <网友地址>` 显示虚拟界域/城市/区/门牌（非真实IP）；`pet visit <网友地址>` 串门（本地 AI 模拟对话）。
协议：UDP:47333 发现+敲门，HTTP:47334 串门；`community_id` 识别同社区，不广播密钥；只交换文本。

## 节日装扮（提示词 + 穿戴规则）
```bash
pet outfits              # 装扮库（每个装扮=提示词描述+穿戴规则）
pet outfit auto          # 按当前节日自动穿戴（冬至/圣诞…）
pet outfit <id|off>      # 穿/脱
pet outfits generate <节日> [N]   # LLM 生成新节日装扮
```
装扮以**提示词**保存（兼容不同宠物），配**穿戴规则**（anchor 锚点/scale 相对体型缩放/avoid 避开眼嘴/layer 层级）防穿模与尺寸不合。
参数化绘制原语：圣诞帽/鹿角/毛线帽/围巾/捧汤圆/捧礼物/飘雪/热气/披风/眼镜。节日当天守护进程自动穿戴并通知。

## 节日限定动作 + 主动邀请
节日**前一天（前夜预热）+ 当天**宠物会做限定动作/展示节日大图并主动邀请你参与（邀请每天一次，动作/大图一天内随机多场展示，守护进程自动触发；节日过后装扮与效果自动取消）：
- 冬至 🥟 包饺子/汤圆请你趁热吃 · 圣诞 🎄 装饰圣诞树 · 中秋 🥮 吃月饼赏月 · 元宵 🏮 提灯笼逛灯会
- 元旦 🎆 跨年大图：夜空星月+年份横幅+三朵错峰烟花+城市天际线，宠物招手一起跨年（桌面高质量场景，同圣诞树）
- `pet festival [节日id]` 手动触发；接受邀请（"一起吃/好呀"）宠物开心+能量。
- 动作优先级：LLM等待 > 节日限定 > 对话活动 > 静态模式 > 心情动画。

## 纪念日与记忆
**个人纪念日**（从聊天学习）：
- 跟宠物说"叫我爸爸/妈妈"，它会追问"你跟妈妈什么时候在一起的呀？"并记住恋爱纪念日；聊天提到的生日等也会被记住。
- `pet memories list/add <名字> <月> <日> [类型]/rm <id>`；到期自动送温暖祝福。
**国家纪念日**（庄严肃穆模式）：
- 12/13 南京大屠杀死难者国家公祭日（佩素菊白花·哀悼）、9/3 抗战胜利纪念日（戴军帽·致敬）、9/30 烈士纪念日（白花）。
- 当日宠物**安静肃立/低头默哀，不蹦跳卖萌不說快乐**，语气庄重，表达"铭记历史、缅怀先烈、珍爱和平"。
- `pet memorial` 查看；`pet memories` 管理个人记忆。

## 分级记忆与情绪内心
- **碎碎念小孩**：初始人格是话多好奇、奶声奶气的小孩，随阶段成长渐稳；情绪写在表情/动作上，真实情绪隐藏，可谈心。
- **分级情景记忆**（`memory.py`）：清晰(≥0.7) → 模糊(≥0.35) → 遗忘。按遗忘曲线衰减，**重要的事记得牢、琐碎事很快模糊遗忘**。
- **模糊化复述**：模糊层真的丢细节——数字/日期糊成"几/那天"、括号细节丢弃、只留主干（按记忆id稳定模糊，不会每次变）；遗忘层只剩线索（"隐约记得跟「一起玩」有关？"），不泄露内容。
- **提起则重固化**：用户提起某段记忆（关键词重合）→ 重新强化（快忘的事增益更大），且本次对话细节恢复清晰；当时有记忆点的事初始强度高。
- **情绪轨迹因果**（`emotion_log`）：被摸摸/被夸奖/被拒绝/没人陪…都记入48h轨迹，LLM 拿到的是"下午被夸很开心→晚上没人陪慢慢低落→刚才被摸摸又好了"这条变化过程，而非瞬时值；说话体现因果。
- **快捷回复偏好**：宠物记住你常点哪类回复（关爱/夸奖/玩耍/投喂/提问/拒绝），主动迎合——爱夸它就多炫耀等夸奖、常抱它就撒娇卖乖、常拒绝就小心翼翼看脸色；生成快捷回复时至少1个贴合你的偏好。桌面点击/手打快捷标签/需求答应拒绝均计入。
- 重要经历（出生/进化/变异/节日/被安慰/玩耍）自动记下；`pet memory list/record/recall/forget` 管理。

## 自创动作 + 炫耀邀玩
- 宠物会**自主用 LLM 编创新动作**（在姿势参数空间内编舞：位移/缩放/眼睛/嘴巴/特效道具组合），学会后得意炫耀并邀请你陪玩。
- 守护进程每隔几小时可能触发一次"学会新动作"通知（✨ + 快捷回复"陪我玩/表演一个"）；动画导演也会偶尔表演已学动作。
- 你说"陪我玩/表演"→ 宠物表演自创动作；`pet actions list/learn/perform <名字>` 管理。
- 实测自创「旋转闪耀跳」：转圈蹦高撒星星，表演后还撒娇求挠后背。

## 玩耍零花钱（token 预算）
- 宠物自主玩耍/编动作等 LLM 调用消耗每日 token 预算（默认 **10M/天**），从 **LLM 响应体 usage** 统计。
- `pet budget` 查看用量/剩余；`pet budget set <token>` 调整限额。
- 接近限额（80%/95%/100%）宠物用**符合性格的语气撒娇提醒**（"爸爸，我要出去玩，没钱了"），花光则自主玩耍停止（用户聊天仍可）。
- 实测 90% 告警：*"token零花钱只剩最后一咪咪啦，爸爸再不给我续的话，团子就没法出门跟补丁熊玩啦"*。

## 多视角（查看背后翅膀等变异）
像素风多视角渲染，方便查看背面变异：
- `pet show --view front|back|side`：正面 / **背面（清楚看翅膀/背纹/尾巴）** / 侧面轮廓。
- 桌面：悬停出现 **🔄 旋转按钮**循环切换视角；右键→视角菜单。
- 背面视角：无脸、突出翅膀、背部中线、居中尾巴；侧面：单眼鼻突轮廓。其他背部变异（背纹等） likewise 可见。

## 预置动作库 + 即时表演
- **35 个预置动作剪辑**（含 spin旋转/dance跳舞/nod点头/shake摇头/roll打滚/jump跳跃/peek张望/clap鼓掌 等），
  说到即可表演，**无需"进房间准备"**。
- **关键词即时触发**：对话提到"转个圈/跳舞/点头…"→ 立即播放对应动画（`animation.match_action`），
  不再每次进房间等待。旋转通过 front→side→back→side 视角循环模拟转身。
- **预生成**：孵化时后台预编创一批本地动作备用；`pet actions pregen` 手动预生成。

## 动作交流与训练计划
- **自创动作是用户本地动作**（不进官方仓库）：`pet actions learn/learned/perform`。
- **向其他宠物交流学动作**：串门/朋友互动时有几率学会对方动作（标注"从XX学的"），并向用户炫耀。
- **用户反馈**：夸奖（"很好/好棒"）→ 宠物得意开心；提修改意见（"能不能跳更高/换个样子"）→ 宠物按意见调整动作配方再表演。
- **训练计划包**：预置动作分包（基础/舞蹈/卖萌），`pet actions packages/install <包>` 下载扩展。
- **贡献到官方仓库**：`pet actions show <动作>` 给店员看 → 店员问"教给这里的小动物好吗" → 同意发起 PR/MR。
  配置 `action_repo.mode=git`+`path`（+gh/glab）自动建分支提交并开 PR/MR；默认导出贡献文件到 contributions/。

## 动画系统 + 自由旋转
- **动作 = 一段动画**：`animation.py` 关键帧剪辑系统，22 个内置动作剪辑 + 自创/训练计划配方统一为 clip，
  数值字段插值平滑播放（时间驱动，非简单两帧切换）。桌面 80ms  tick 流畅播放。
- **自由 360° 旋转**：`pet voxel` / 桌面 🧊 按钮 / 右键→3D预览。体素模型**拖动任意旋转**（非仅三方向），
  滚轮缩放、自动旋转可停，**点动作条播放动画**（idle/hop/wave/wag/sparkle/walk/turn/rest），3D 模型随动作实时动画。
- 日常 2D 展示也有 front/back/side 视角；3D 预览提供完整自由旋转。

## 体素 3D 预览 + 像素特写
- **体素 3D（我的世界风格）**：`pet voxel` 或桌面右键→🧊3D预览。把像素基因挤出成 voxel 模型，
  Qt 软件渲染可旋转 3D（拖动旋转/滚轮缩放/自动旋转），无需 OpenGL。**日常仍用 2D 展示**。
- **像素特写大图**：`pet show --closeup face|eyes|wings` 或右键→✨特写。64×64 局部放大+细节
  （脸部 sparkle 眼睛/睫毛/渐变腮红，翅膀羽毛纹理）。

## 软件图标 + 欢迎页
- **软件图标**：像素爪印徽章（`logo.py`），多尺寸安装到图标主题，`.desktop` Icon=console-pet，
  Qt 窗口 setWindowIcon → 任务栏/按钮显示。`pet logo --install` 可重装图标。
- **终端欢迎页**：`pet welcome`（Logo + 标题 + 当前宠物 + 快速开始）；首次无宠物显示领养邀请。
  `pet init` 已把启动命令设为 `pet welcome`，新终端进入即见欢迎页。也可用于终端信息展示。

## 常用命令
| 命令 | 说明 |
|---|---|
| `pet show` / `pet status` | 像素画 / 详细状态（`pet show --action sleep` 看指定动作） |
| `pet_chat 内容` / `pet_chat -c` | 一次性 / 连续聊天 |
| `pet wear list` / `pet wear scarf` | 查看 / 穿戴装扮 |
| `pet outing` / `pet play` / `pet think` | 手动触发出门/玩耍/想法 |
| `pet friends` / `pet diary` | 朋友 / 日记 |
| `pet daemon start|stop|status` | 守护进程 |
| `pet tick` | 手动跑一次生活循环（调试） |
| `pet rename 新名字` | 改名 |

## 配置
`~/.console_pet/config.json`（全平台统一；可选，覆盖默认值）：
```json
{
  "llm": {"protocol": "responses", "base_url": "https://你的网关/v1",
          "api_key": "你的key", "model": "模型名", "vision": true, "timeout": 90},
  "tick_seconds": 60,
  "proactive_interval_minutes": [25, 35],   // 白天约30分钟一件事
  "sleep_hours": [23, 7],                   // 深夜睡觉，主动对话=0
  "mutation_interval_days": [7, 15],        // 变异节奏
  "energy_per_level_sq": 15,                // 升到 Lv n 需要累计 15*n² 能量
  "egg_hatch_energy": 4,
  "desktop": {"animation": "lively", "static_pose": "idle"}
}
```
LLM 配置详见上文"配置 LLM"节（`pf setup` 向导）。
能量 = (输入+输出 token + 0.1×缓存 token)/1000，按天从 cc-switch 汇总；聊天/玩耍也给少量能量。

数据都在 `~/.console_pet/`：`state.json`（状态）、`chat.jsonl`（聊天记录）、
`events.jsonl`（日记）、`notifications.jsonl`（留言箱）。删掉 `state.json` 即可重新孵化。

## zsh 集成（pet init 输出的内容）
```zsh
setopt PROMPT_SUBST
PROMPT='$(pet prompt 2>/dev/null) '"$PROMPT"
console_pet_precmd() { pet notify 2>/dev/null }
precmd_functions+=(console_pet_precmd)
pet show 2>/dev/null   # 启动时显示，可替代 pokemon-colorscripts
```

## 平台支持（明确边界）
| 后端 | 体验 | 说明 |
|---|---|---|
| **KDE Wayland + layer-shell** | ✅ 完整 | 真置顶、失焦不灰、不抢焦点、拖动零合成器往返。需系统 PySide6 + `libpethelper.so`（`scripts/build-layer-helper.sh`） |
| Wayland（非 KDE） | ⚠️ 部分 | KWin keepAbove 脚本；其它 compositor 不保证置顶 |
| X11 | ⚠️ 回退 | 普通置顶窗（`_NET_WM_STATE_ABOVE`），无 layer-shell 特性 |
| **Windows 10/11** | ✅ 完整 | 全屏透明分层窗：真置顶/点击穿透/不抢焦点/单实例/托盘，PowerShell 提示符接入（已实测验收） |
| macOS | ⚠️ 尽力 | 普通置顶窗，像素/终端功能可用，桌面悬浮特性受限 |

后端由 `compositor.detect()` 自动选择。**核心体验以 KDE Wayland 为准**，不承诺全平台一致。

## 代码结构（重构后）
- `desktop.py`：窗口管理 + 主循环（PetWindow）
- `desktop_widgets.py`：交互控件（气泡堆叠/流式布局/快捷回复/像素聊天按钮）
- `desktop_debug.py`：调试/截图钩子（仅环境变量触发）
- `compositor.py`：合成器后端探测与置顶适配
- `sprites.py`：场景/形象程序化渲染
- `tests/`：纯函数单测（genome/sprites/address/budget）+ 情绪/记忆单测 + 事件总线/配置缓存单测

## 开发 / 测试
```sh
PYTHONPATH=src python -m unittest discover -s tests   # 纯函数单测
scripts/build-layer-helper.sh                          # 构建 Wayland helper
pf-desktop                                             # 启动桌面
```
性能（空闲 CPU 约降一半）：
- 层级/掩码**事件驱动**：只在布局/可见性变化时更新，兜底定时器降为 500ms
- 空闲动作自动降帧（200ms/tick）+ 半帧量化；画面没变不 `setPixmap`（避免整层表面重绘）
- 渲染两级缓存：输入→QPixmap（连像素绘制都省）+ 渲染字节→QPixmap
- 状态读取缓存 1s；配置按 mtime 缓存；事件日志**增量读取**（不再每次全量重解析）
- 剖析钩子：`PET_PERF_PROBE=/tmp/perf.txt pf-desktop`（12 秒 cProfile 采样）
