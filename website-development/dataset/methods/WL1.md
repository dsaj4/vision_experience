# WL1 · 上线前，把每个试用按钮都点一遍

> 预览里点得通，发给别人却打不开。还有哪些入口容易漏掉？

**来源**　Unbounce · Classic Builder 文档 · [Classic Builder Pre-Launch Checklist](https://documentation.unbounce.com/hc/en-us/articles/360038986372-Classic-Builder-Pre-Launch-Checklist)　·　材料 `983A9EC8`　·　核对日期 2026-12-12

## 结构

**按页面功能逐项检查。** 同一个目标可能藏在文字、按钮和图片里。把每个入口都点一遍，对照最后打开的地址。页面有表单时，还要查提交结果去了哪里。

- 落地页 → 逐个点击核对 → 链接去向（Test Page Links · `redirect to the right`）
- 落地页 → 有表单才检查 → 字段与提交（Double-check Your Form Fields · `added a form`）

## 做法

- 核对发布地址。如果页面连接了客户管理系统，或嵌了自定义脚本、转化追踪，分别跑一次测试。（Domain、Integration、Scripts）
- 看一遍手机版的文字和品牌样式。逐条点开链接，对照预期地址，换一个浏览器再试。（Mobile Version、Brand Alignment、Test Page Links、Other Browsers）
- 用了表单就检查必填项，看看提交的数据去了哪里。如果统计里混进测试操作，按平台说明处理测试数据。（Form Fields、Reset Your Test Data）

## 用于任务 W

**先试试**　记下设备、按钮位置、预期地址和实际打开的页面。首屏和页尾各有一个“试用”时，两个都要测，修完再复查。

**注意**　原文针对 Unbounce 的 Classic Builder。换平台仍可沿用逐项检查的思路。处理测试数据前要先和真实业务记录分清楚。

## 接着当前对话做

**这轮目标**　逐个核对已做好的按钮

**接手材料**　现有 HTML、已上线页面的链接清单或测试记录

**AI 先做**　枚举首屏、页中、页尾的试用入口，对照预期地址找出空值、占位符和意外回跳。只给异常入口的修改片段，保留其他链接。

**你来定**　哪个网址是正式试用入口，哪些跳转是预期行为。

**怎样验收**　每个异常都能对回具体入口。核过地址和实际点开两种状态分开写。

**交回格式**　入口位置｜预期地址｜实际去向｜异常修订｜复测状态

**材料不足**　只能读到静态链接时，给出地址差异和待点击清单。跳转结果保留为未测。
