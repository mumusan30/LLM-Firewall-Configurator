
# eKitEngine USG6000F-S原子化设备功能 (V7 终极迭代版)

## 系统基础
1. 设置设备名称
```
sysname <设备名称>
示例：sysname DeviceA
```
2. 批量创建VLAN
```
vlan batch <VLAN ID列表>
示例：vlan batch 1 10
```
3. 提交引擎配置
*(💡实战避坑指南：仅在配置了URL过滤、反病毒(AV)、入侵防御(IPS)、自定义应用等 L7 业务感知功能时，才必须执行此命令激活引擎。如果是仅基于IP、端口、时间段的基础四层访问控制，配置后即刻生效，无需执行此操作。)*
```
engine configuration commit
示例：engine configuration commit
```
4. 保存配置信息（以便设备下次启动时自动加载）
```
save
示例：save
```

## 安全区域配置
*(💡实战避坑指南：设备自带的 Local 区域代表防火墙自身，优先级固定为 100，无需也无法在脚本中手动下发配置。)*
1.创建或进入安全区域
```
firewall zone <安全区域名称>
示例：firewall zone dmz 或 firewall zone trust
```
2.设置接口IP
```
interface <接口类型> <接口编号>
ip address <IP地址>
示例：
interface GE0/0/1
ip address 10.2.0.1 255.255.255.0
```
3.将接口加入当前安全区域
```
add interface <接口类型> <接口编号>
示例：add interface ge 0/0/1 或 add interface GE0/0/2
```
4.设置安全区域的优先级(可选)
```
set priority <优先级数值>
示例：set priority 50
```

## 安全对象配置
1.创建基于 IP 地址的地址对象集
```
ip address-set <地址集名称> type object
示例：ip address-set server_deny type object
```
2.往地址集添加IP或IP范围（实战推荐：定义连续IP段时必须使用 range 关键字）
```
address <条目编号> <IP地址> mask <掩码长度>
address <条目编号> range <起始IP> <结束IP>
示例（单IP）：address 0 10.1.1.2 mask 32
示例（IP范围）：address 1 range 10.3.0.2 10.3.0.20
```
3.创建时间段
```
time-range <时间段名称> <起始时间> to <结束时间> daily
示例：time-range time_deny 08:00 to 17:00 daily
```
4.创建服务集（实战强烈推荐将非知名端口封装为服务集，便于统一维护和策略复用）
```
ip service-set <服务集名称> type object
示例：ip service-set server1_port type object
```
5.在服务集中定义服务协议及端口
```
service <序号> protocol <协议名> source-port <起始源端口> to <结束源端口> destination-port <目的端口>
示例：service 0 protocol tcp source-port 0 to 65535 destination-port 8888
```

## 安全策略配置 (含审计日志、对象化标准与防逃逸)
1.创建并命名一条安全策略规则
```
rule name <策略规则名称>
示例：rule name policy_sec_deny1
```
2.开启策略会话日志记录（旁路审计与行为溯源必备，无说明时无需开启）
```
policy logging
```
3.设定源/目的安全区域（旁路单臂检测时，源和目的配置为相同区域即 Intra-zone 策略）
```
source-zone <安全区域名称>
destination-zone <安全区域名称>
示例（常规跨域）：source-zone trust 且 destination-zone untrust
示例（旁路域内）：source-zone untrust 且 destination-zone untrust
```
4.设定源/目的地址（首选：引用地址对象集方式）
```
source-address address-set <地址集名称>
示例：source-address address-set server_deny
```
5.设定源/目的地址（备选：免对象直写方式，注意系统版本兼容性，推荐使用点分十进制全掩码）
```
source-address <IP地址> <子网掩码前缀或全格式掩码>
destination-address <IP地址> <子网掩码前缀或全格式掩码>
示例：source-address 10.3.0.0 24
示例：destination-address 10.2.0.10 mask 255.255.255.255
```
6.设定服务（首选：引用预定义服务或自定义服务集，利于解耦）
```
service <服务集名称或预定义服务>
示例：service server1_port 或 service ftp
```
7.设定服务（备选：免对象直写协议与端口方式）
```
service protocol <协议名> source-port <起始源端口> to <结束源端口> destination-port <目的端口>
示例：service protocol tcp source-port 0 to 65535 destination-port 443
```
8.设定时间段（引用对象）
```
time-range <时间段名称>
示例：time-range time_deny
```
9.设定具体应用与防逃逸特征拦截
```
application app <应用名称>
示例：application app UD_upgrade_os
示例（拦截DoH）：application app DNS_Over_HTTPS
示例（拦截ECH）：application app DNS_ECH
```
10.设定应用大类与子类
```
application category <应用大类> sub-category <应用子类>
示例：application category Entertainment sub-category Media_Sharing
```
11.引用入侵防御配置文件
```
profile ips <配置文件名称>
示例：profile ips default
```
12.在安全策略中调用反病毒配置文件
```
profile av <配置文件名称>
示例：profile av profile_http_pop3
```
13.在用户上网安全策略中引用URL过滤配置文件
```
profile url-filter <配置文件名称>
示例：profile url-filter profile_url_research
```
14.配置策略动作（旁路检测时即使是恶意流量也要设为 permit 才能送入引擎分析）
```
action <permit 或 deny>
示例：action permit
```

## 二层交换与旁路检测 (Bypass/TAP) 配置
1.将接口切换为二层模式（接收镜像流量的前提）
```
portswitch
```
2.配置接口为 Trunk 模式并放行特定 VLAN（防止携带原始 VLAN 标签的镜像报文被丢弃）
```
port link-type trunk
port trunk allow-pass vlan <VLAN ID列表>
示例：port trunk allow-pass vlan 10 20
```
3.开启旁路检测模式（核心指令：只监听检测，绝对不向外转发，防环路）
```
detect-mode tap
```

## 业务感知与自定义应用配置
1.进入业务感知视图
```
sa
```
2.创建自定义应用并配置标签属性（实战推荐：添加 label 有助于后期流量统计与可视化归类）
```
user-defined-application name <应用名称>
 label <标签组合>
示例：user-defined-application name UD_upgrade_os
示例： label Bandwidth-Consuming Mobile-Supported
```
3.创建应用规则
```
rule name <规则编号或名称>
示例：rule name 1
```
4.配置规则匹配的协议与端口（实战推荐：为 HTTP/HTTPS 等不同端口拆分 rule，提升匹配精确度）
```
protocol <协议名称>
port <端口号>
示例：protocol tcp
示例：port 80
```
5.配置报文特征签名
```
signature context packet direction request plain-string "<特征字符串>" field General-Payload
示例：signature context packet direction request plain-string "*****" field General-Payload
```
6.提交引擎配置（激活自定义应用，必须执行）
```
engine configuration commit
示例：engine configuration commit
```

## ASPF 配置
1.进入安全区域的域间视图
```
firewall interzone <区域1> <区域2>
示例：firewall interzone trust dmz 
```
2.开启特定协议的 ASPF 检测 
```
detect <协议名称> 
示例：detect ftp 
```

## NAT配置
1.进入NAT策略视图
```
nat-policy
```
2.创建NAT策略规则
```
rule name <策略规则名称>
示例：rule name policy_nat1
```
3.配置NAT源区域
```
source-zone <安全区域名称>
示例：source-zone untrust
```
4.配置NAT目的区域
```
destination-zone <安全区域名称>
示例：destination-zone trust
```
5.配置NAT转换前的目的地址
```
destination-address <转换前公网IP> <掩码长度>
示例：destination-address 1.1.1.10 32
```
6.配置转换前匹配的服务
```
service <服务名称>
示例：service sip
```
7.设置目的NAT转换动作及转换后的私网IP与端口
```
action destination-nat static address-to-address address <转换后私网IP> <端口号>
示例：action destination-nat static address-to-address address 10.2.0.2 5060
```
8.创建 NAT 地址池（开启 PAT 端口转换模式并配置黑洞路由）
```
nat address-group <地址池名称>
mode pat
route enable
示例：nat address-group addressgroup1
```
9.配置 NAT 地址池的公网 IP 范围 
```
section <序号> <起始IP> <结束IP>
示例：section 0 1.1.1.10 1.1.1.11
```

## 域间与 ALG 配置
1.进入安全区域的域间视图
```
firewall interzone <区域1> <区域2>
示例：firewall interzone trust untrust
```
2.开启特定协议的 ALG (ASPF) 检测
```
detect <协议名称>
示例：detect sip
```

## 检查配置结果
1.查看防火墙会话表 
```
display firewall session table 
```
2.查看是否存在 IPCAR 的告警日志 
```
display logbuffer module DEFEND_IPCAR
```
3.查看 IP 监控表中各 IP 的新建连接速率 
```
display firewall defend ipcar table all
```
4.查看入侵防御的统计信息
```
display ips statistics 
```
5.查看反病毒相关的统计信息
```
display file-frame statistics
```

## 接口与流量统计配置
1.进入指定接口
```
interface <接口类型> <接口编号>
示例：interface ge 0/0/1
```
2.开启接口的 DDoS 流量统计功能（绑定外网接口，统计入站流量） 
```
anti-ddos flow-statistic enable
```

## DDoS 全局基础配置
1.配置 DDoS 防护模式
```
ddos-mode <模式>
示例：ddos-mode detect-clean
```
2.开启自定义 IP 防御功能
```
anti-ddos ip user-defined enable
```
3.配置需要进行 DDoS 防护的目标 IP 地址（例如内部服务器 IP） 
```
anti-ddos ip address <IP地址> <掩码长度>
示例：anti-ddos ip address 10.2.1.1 32
```

## DDoS 阈值学习配置
1.配置阈值学习时长 
```
anti-ddos baseline-learn learn-duration <时长(分钟)>
示例：anti-ddos baseline-learn learn-duration 10080
```
2.配置阈值学习容忍度 
```
anti-ddos baseline-learn tolerance-value <容忍度百分比>
示例：anti-ddos baseline-learn tolerance-value 300
```
3.启动阈值学习 
```
anti-ddos baseline-learn start
```
4.查看阈值学习结果
```
display anti-ddos baseline-learn result
```

## 具体攻击防范配置 (SYN & HTTP Flood)
1.开启 SYN Flood 源探测防范 
```
anti-ddos syn-flood source-detect
```
2.开启首包丢弃功能（辅助防御 SYN 攻击）
```
anti-ddos first-packet-check syn
```
3.设置 SYN Flood 攻击告警/防御阈值 
```
anti-ddos syn-flood defend alert-rate <报文速率(pps)>
示例：anti-ddos syn-flood defend alert-rate 3000
```
4.开启 HTTP Flood 源探测防范及验证模式
```
anti-ddos http-flood source-detect mode <模式>
示例：anti-ddos http-flood source-detect mode redirect
```
5.设置 HTTP Flood 攻击告警/防御阈值 
```
anti-ddos http-flood defend alert-rate <报文速率(pps)>
示例：anti-ddos http-flood defend alert-rate 9000
```

## DDoS 优雅降级 (Bypass) 配置
1.开启优雅降级功能功能 
```
firewall feature-bypass enable
```
2.开启 DDoS 防范特性的 Bypass 并设置级别和优先级
```
firewall feature-bypass ddos enable level <级别> priority <优先级>
示例：firewall feature-bypass ddos enable level 1 priority 2
```
3.设置 Bypass 状态的最短保持时间 
```
firewall feature-bypass bypass detection-time <时间(秒)>
示例：firewall feature-bypass bypass detection-time 10
```
4.设置 CPU 利用率的进入 Bypass 阈值和恢复阈值 
```
firewall feature-bypass threshold <进入阈值> restore <恢复阈值>
示例：firewall feature-bypass threshold 90 restore 75
```

## 流量型攻击动态限流配置
1.开启流量型攻击动态限流功能 
```
anti-ddos auto-defend traffic-policy enable
```
2.配置限制流量型攻击的最大流速（CAR限速） 
```
anti-ddos auto-defend car <报文速率(pps)>
示例：anti-ddos auto-defend car 50000
```
3.开启会话型流量攻击动态限流功能 
```
anti-ddos auto-defend base-session enable
```
4.配置会话报文速率告警阈值和最大阈值 
```
anti-ddos auto-defend base-session alert-rate <告警阈值(pps)> max-rate <最大阈值(pps)>
示例：anti-ddos auto-defend base-session alert-rate 100000 max-rate 200000
```
5.配置自动下发的动态规则的老化时间
```
anti-ddos auto-defend rule aging-time <时间(分钟)>
示例：anti-ddos auto-defend rule aging-time 30
```

## 每IP新建连接限速 (IPCAR) 配置
1.全局配置基于源 IP 的最大新建连接速率 
```
firewall defend ipcar source session-rate-limit <速率(个/秒)>
示例：firewall defend ipcar source session-rate-limit 500
```
2.全局配置基于目的 IP 的最大新建连接速率 
```
firewall defend ipcar destination session-rate-limit <速率(个/秒)>
示例：firewall defend ipcar destination session-rate-limit 1000
```
3.全局配置源/目的 IP 限速的防范动作（告警或丢弃） 
```
firewall defend ipcar <source 或 destination> mode <alert 或 drop>
示例：firewall defend ipcar source mode drop
```
4.在特定接口上开启基于源 IP 的新建连接限速 
```
firewall defend ipcar source session-rate-limit enable
```
5.在特定接口上开启基于目的 IP 的新建连接限速 
```
firewall defend ipcar destination session-rate-limit enable
```

## 基于 CPU 使用率的新建会话抑制配置
1.全局开启新建会话速率控制功能
```
firewall session create-rate-control enable
```
2.配置触发限制和恢复正常的 CPU 使用率阈值 
```
firewall session create-rate-control cpu-usage <触发阈值%> <恢复阈值%>
示例：firewall session create-rate-control cpu-usage 90 70
```

## 反病毒配置文件 (性能优化升级版)
1. 创建并进入反病毒配置文件（建议按业务场景专款专用）
```
profile type av name <配置文件名称>
示例：profile type av name profile_http_pop3
```
2. 开启并配置特定业务协议的病毒检测方向及动作
```
<协议名称>-detect direction <download/upload> action <block/alert/permit>
示例：http-detect direction download action block
```
3. 显式关闭无关协议的病毒检测功能（极致性能优化，强烈建议）
```
undo <协议名称>-detect enable
示例：undo ftp-detect enable
示例：undo smtp-detect enable
示例：undo imap-detect enable
示例：undo nfs-detect enable
示例：undo smb-detect enable
```
4. 配置反病毒例外（放行误报或信任的特定病毒特征码）
```
exception av-signature-name <病毒特征名称>
示例：exception av-signature-name EICAR.Test.FILE.1
```

## DNS与URL远程查询基础配置
1. 开启DNS解析并配置DNS服务器（确保设备能解析远端调度服务器域名）
```
dns resolve
dns server <IP地址>
示例：dns server 10.2.0.70
```
2. 配置URL远程查询服务器的国家名称
```
country <国家代码>
示例：country CN
```
3. 配置URL过滤远程查询的超时时间与超时动作
```
url-filter query timeout time <时间(秒)> action <allow 或 block>
示例：url-filter query timeout time 3 action allow
```

## URL过滤配置文件 (精细化控制升级版)
1. 创建并进入URL过滤配置文件
```
profile type url-filter name <配置文件名称>
示例：profile type url-filter name url_profile_01
```
2. 开启针对HTTPS流量的不解密URL过滤功能
```
https-filter enable
```
3. 设置所有预定义URL分类的缺省动作
```
default action <allow 或 block>
示例：default action block
```
4. 针对特定预定义URL大类设置动作
```
category pre-defined category-id <大类ID> action <allow 或 block>
示例：category pre-defined category-id 15 action allow
```
5. 针对特定预定义URL子类设置动作（常用于穷举阻断）
```
category pre-defined subcategory-id <子类ID> action <allow 或 block>
示例：category pre-defined subcategory-id 101 action block
```
6. 添加URL白名单/黑名单规则（相比host更精准，支持完整路径匹配）
```
add whitelist url <URL字符串>
add blacklist url <URL字符串>
示例：add blacklist url [www.example1.com](https://www.example1.com)
```
7. 添加HOST白名单/黑名单规则（仅匹配域名主体）
```
add whitelist host <主机名>
add blacklist host <主机名>
示例：add whitelist host www.example.org
``` 

## Syslog 格式日志发送配置
1. 开启信息中心（Syslog基础前提）
```
info-center enable
```
2. 配置特定功能日志输出的信息通道
```
info-center source <功能> channel <通道号>
示例：info-center source ips/av/url/policy/atk channel 2
```
3. 指定Syslog日志主机的IP地址
```
info-center loghost <日志主机IP>
示例：info-center loghost 172.16.110.168
```
4. 开启业务日志的Syslog格式输出
```
firewall log service log-type syslog
```

## Dataflow 格式业务日志发送配置
1. 配置Dataflow格式日志的主机IP与端口
```
firewall log host <主机编号> <日志主机IP> <端口号>
示例：firewall log host 1 172.16.110.168 9002
```
2. 配置发送Dataflow日志的源IP与源端口
```
firewall log source <源IP地址> <端口号>
示例：firewall log source 172.16.81.1 6666
```
3. 配置与SecoManager对接的日志密码
```
firewall log password <密码密文或明文>
示例：firewall log password $1d$OwseVRh@LH}ZeTBm$1nH4$ab>d(N{-%0!ab48y=Ic*xEUR4pVhR2"9- ~ ,$
```
4. 全局开启Dataflow日志输出
```
dataflow enable
```
5. 开启特定功能的Dataflow输出
```
dataflow type <功能> enable
示例：dataflow type ips/av/url/policy/ddos enable
```
