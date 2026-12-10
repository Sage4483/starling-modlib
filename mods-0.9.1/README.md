# 0.9.1 的 smod（新文件夹，与 `mods/` 分开）

这里的每个 `.smod` 都是为本仓库的 0.9.1 源码树（Sunrise 内核，commit
`8eb271b31629aa7941618596b70ca93fc576fcb5`）准备的。`mods/` 里放的是早先那批，保持原样不动。

| 文件 | 模组 id | 说明 |
| --- | --- | --- |
| `bridging.smod` | `bridgingmod` | 桥接（原版没有的方块连接） |
| `ultimine.smod` | `sunny_ultimine` | 连锁挖掘 |
| `appleskin.smod` | `appleskin` | 饱食度/饥饿提示 |
| `jade.smod` | `jade` | 准星信息 |
| `shulker.smod` | `shulker_tooltip` | 潜影盒内容提示 |
| `frontier.smod` | `frontier` | 地图/路点（注入 options 页） |
| `supercam.smod` | `supercam` | 变焦/自由视角（注入 options 页） |
| `gamma.smod` | `gamma` | 亮度覆盖（注入渲染 tick） |

构建时工作流优先取这里的文件，取不到才回落到 `mods/`：

```
for id in $MODS; do
  if [ -f "mods-0.9.1/$id.smod" ]; then packages+=("mods-0.9.1/$id.smod"); else packages+=("mods/$id.smod"); fi
done
```

`guideme` 没有放进来：它不在编译列表里（Jade 的命令手册功能暂时不带）。
