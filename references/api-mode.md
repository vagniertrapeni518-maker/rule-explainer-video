# 备用模式：用 API 自动读图写分镜

这是备用方式，平时不需要。它会把项目页图片发给你配置的兼容 OpenAI 接口的模型服务。

## 配置

三选一均可，推荐环境变量：

- REV_API_KEY：接口密钥
- REV_API_BASE：接口地址，例如 https://example.com/v1
- REV_API_MODEL：支持看图的模型名

也可以把 assets/api_config.example.json 复制为用户主目录下的 .rule-explainer-api.json，再填写 key、base、model。这个文件不要转发给别人。

## 运行

```
render.bat --api "图片路径" "工作空间\规则视频\项目名" --workspace "工作空间"
```

程序会把图片存成项目文件夹里的 项目页.png，读图生成 分镜.json 并出片到 成片\v1。之后想修改，仍然按原来的方式改 分镜.json 再渲染。再次用 --api 会覆盖项目文件夹里的 分镜.json，已出的旧版视频和对应分镜存档不受影响。
