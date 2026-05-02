# 思科安全防火墙 ASA 防火墙原子化设备功能

## 访问控制 Access Control

### 访问控制对象 Objects for Access Control

#### 配置网络对象和组 Configure Network Objects and Groups

##### 配置网络对象 Configure a Network Object

1. 创建或编辑网络对象
```
object network <对象名称>
示例：object network email-server
```
2. 添加单个主机地址 (IPv4/IPv6)
```
host {<IPv4地址> | <IPv6地址>}
示例：host 10.2.2.2
```
3. 添加子网或网络地址
```
subnet {<IPv4地址> <IPv4掩码> | <IPv6地址>/<IPv6前缀>}
示例：subnet 10.0.0.0 255.0.0.0
```
4. 添加地址范围
```
range <起始地址> <结束地址>
示例：range 10.1.1.1 10.1.1.50
```
5. 添加完全限定域名 (FQDN)
```
fqdn [v4 | v6] <完全限定域名>
示例：fqdn v4 www.example.com
```
6. 添加描述信息（可选）
```
description <字符串>
示例：description Web Server
```

##### 配置网络对象组 Configure a Network Object Group

1. 创建或编辑网络对象组
```
object-group network <组名称>
示例：object-group network admin
```
2. 向组中添加单个主机
```
network-object host {<IPv4地址> | <IPv6地址>}
示例：network-object host 10.1.1.1
```
3. 向组中添加网络或子网
```
network-object {<IPv4地址> <IPv4掩码> | <IPv6地址>/<IPv6前缀>}
示例：network-object 10.1.1.0 255.255.255.0
```
4. 向组中添加现有网络对象
```
network-object object <对象名称>
示例：network-object object existing-object-1
```
5. 嵌套现有网络对象组
```
group-object <对象组名称>
示例：
object-group network admin
group-object eng
group-object hr
group-object finance
```
6. 添加描述信息（可选）
```
description <字符串>
示例：description Admin Group
```

#### 配置服务对象和组 Configure Service Objects and Groups

##### 配置服务对象 Configure a Service Object

1. 创建或编辑服务对象
```
object service <对象名称>
示例：object service SSH
```
2. 添加 IP 协议规范
```
service <协议>
示例：service ip
```
3. 添加 ICMP/ICMPv6 规范
```
service {icmp | icmp6} [icmp-type [<ICMP代码>]]
示例：service icmp echo
```
4. 添加 TCP/UDP/SCTP 规范及端口
```
service {tcp | udp | sctp} [source <操作符> <端口>] [destination <操作符> <端口>]
示例：service tcp destination eq ssh
```
5. 添加描述信息（可选）
```
description <字符串>
示例：description Web Service
```

##### 配置服务组 Configure a Service Group

1. 创建或编辑服务对象组
```
object-group service <对象组名称>
示例：object-group service CommonApps
```
2. 向组中添加 IP 协议服务
```
service-object <协议>
示例：service-object ipsec
```
3. 向组中添加 ICMP/ICMPv6 服务
```
service-object {icmp | icmp6} [icmp-type [<ICMP代码>]]
示例：service-object icmp echo
```
4. 向组中添加 TCP/UDP/TCP-UDP/SCTP 服务及端口（支持混合服务）
```
service-object {tcp | udp | tcp-udp | sctp} [source <操作符> <端口>] [destination <操作符> <端口>]
示例：
service-object tcp destination eq ftp
service-object tcp-udp destination eq www
service-object udp destination eq ntp
```
5. 向组中添加现有服务对象
```
service-object object <对象名称>
示例：service-object object SSH
```
6. 嵌套现有服务对象组
```
group-object <对象组名称>
示例：group-object Engineering_groups
```
7. 添加描述信息（可选）
```
description <字符串>
示例：description General Services Group
```

#### 配置网络服务对象和组 Configure Network-Service Objects and Groups

##### 配置可信 DNS 服务器 Configure Trusted DNS Servers

1. 查看当前下载到数据路径的可信 DNS 服务器
```
show dns trusted-source detail
```
2. 添加或移除明确配置的可信 DNS 服务器（可选）
```
dns trusted-source <IP地址列表>
```
3. 指定信任来源选项（配置服务器、DHCP池、中继或客户端）
```
dns trusted-source {configured-servers | dhcp-pools | dhcp-relay | dhcp-client}
```

##### 配置网络服务对象 Configure Network-Service Objects

1. 创建或编辑网络服务对象
```
object network-service <对象名称>
```
2. 向对象添加域名位置和可选服务
```
domain <域名> [<协议> [<操作符> <端口>]]
示例：domain webex.com tcp eq 443
```
3. 向对象添加子网位置和可选服务
```
subnet {<IPv4地址> <IPv4掩码> | <IPv6地址>/<IPv6前缀>} [<协议> [<操作符> <端口>]]
```

##### 配置网络服务对象组 Configure Network-Service Object Groups

1. 创建或编辑网络服务对象组
```
object-group network-service <组名称>
```
2. 向组中添加网络服务对象成员、域名或子网位置及服务
```
network-service-member <对象名称>
domain <域名> [<协议> [<操作符> <端口>]]
subnet {<IPv4地址> <IPv4掩码> | <IPv6地址>/<IPv6前缀>} [<协议> [<操作符> <端口>]]
```

#### 配置本地用户组 Configure Local User Groups

1. 创建或编辑用户对象组并添加用户或嵌套组
```
object-group user <组名称>
user [<域名>\]<用户名>
user-group [<域名>\\]<用户组名称>
group-object <对象组名称>
```

#### 配置安全组对象组 Configure Security Group Object Groups

1. 创建或编辑安全组对象组并添加安全标签/名称
```
object-group security <组名称>
security-group {tag <SGT编号> | name <安全组名称>}
group-object <对象组名称>
```

#### 配置时间范围 Configure Time Ranges

1. 创建时间范围并添加绝对或周期性时间段
```
time-range <名称>
absolute [start <时间> <日期>] [end <时间> <日期>]
periodic <星期几> <时间> to [<星期几>] <时间>
```

#### 监控对象 Monitoring Objects

1. 显示访问列表或运行配置中的对象与对象组
```
show access-list
show running-config object [id <对象ID> | <对象类型>]
show running-config object-group [id <组ID> | <组类型>]
```

### 访问控制列表

#### 配置 ACL Configure ACLs

##### 配置标准 ACL (Configure Standard ACLs)

1. 配置标准访问控制列表条目（仅限 IPv4）
```
access-list <访问列表名称> standard {deny | permit} {any4 | host <IP地址> | <IP地址> <子网掩码>}
示例：access-list OSPF standard permit 192.168.1.0 255.255.255.0
```

##### 配置扩展 ACL (Configure Extended ACLs)

1. 配置基础允许与拒绝条目
```
access-list <访问列表名称> extended {deny | permit} <协议> <源> <目的>
示例：access-list ACL_IN extended deny tcp 192.168.1.0 255.255.255.0 209.165.201.0 255.255.255.224
```
2. 基于对象组应用扩展 ACL
```
access-list <访问列表名称> extended {deny | permit} <协议> object-group <源组> object-group <目的组> eq <端口>
示例：access-list ACL_IN extended deny tcp object-group denied object-group web eq www
```
3. 绑定时间范围或设置为非激活状态 (Inactive)
```
access-list <访问列表名称> extended <动作> <协议> <源> <目的> [time-range <时间范围名称>] [inactive]
示例：
access-list 104 permit ip host object-group A object-group B inactive
access-list Sales line 1 extended deny tcp host 209.165.200.225 host 209.165.201.1 time-range New_York_Minute
```
4. 混合配置 IPv4 与 IPv6 ACL
```
access-list <访问列表名称> extended permit ip <IPv6源>/<前缀> <IPv4目的> <IPv4掩码>
示例：access-list demoacl extended permit ip 2001:DB8:1::/64 10.2.2.0 255.255.255.0
```

##### 配置 Webtype ACL (Configure Webtype ACLs - 用于 SSL VPN)

1. 拒绝或允许特定 URL、网页及文件路径
```
access-list <访问列表名称> webtype {deny | permit} url <URL字符串>
示例：
access-list acl_company webtype deny url http://*.example.com
access-list acl_file webtype deny url https://www.example.com/dir/file.html
```
2. 使用通配符和范围算符匹配 URL
```
access-list <访问列表名称> webtype permit url <包含通配符的URL>
示例：
access-list test webtype permit url *://ww?.c*co*:8[01]/
access-list test webtype permit url http://www.[a-z]xample?*/
```

##### 配置以太网类型 ACL (Configure EtherType ACLs)

1. 允许或拒绝特定以太网类型流量
```
access-list <访问列表名称> ethertype {permit | deny} {ipx | mpls-unicast | <十六进制值>}
示例：
access-list ETHER ethertype permit ipx
access-list ETHER ethertype permit 0x1234
```

### 访问规则

#### 配置访问控制 Configure Access Control

##### 配置接入组 Configure an Access Group

1. 将访问控制列表 (ACL) 绑定到指定接口或全局应用
```
access-group <访问列表名称> { {in | out} interface <接口名称> [per-user-override | control-plane] | global }
示例：access-group ACL_IN in interface inside
```
2. 配置跨接口或 NAT 环境下的访问控制（需匹配转换后的真实 IP）
```
object network inside-server1
host 10.1.1.1
nat (inside,outside) static 209.165.201.12
access-list outside_access extended permit tcp any object inside-server1 eq www
access-group outside_access in interface outside
```

##### 配置 ICMP 访问规则 Configure ICMP Access Rules

1. 限制 IPv4/IPv6 ICMP 访问流量并设置不可达消息速率
```
icmp {permit | deny} {host <IP地址> | <IP地址> <子网掩码> | any} [<ICMP类型>] <接口名称>
ipv6 icmp {permit | deny} {host <IPv6地址> | <IPv6网络>/<前缀长度> | any} [<ICMP类型>] <接口名称>
icmp unreachable rate-limit <速率> burst-size <突发大小>
```

### ASA and Cisco TrustSec

##### 配置 Cisco TrustSec (Configure Cisco TrustSec)

1. 导入 CTS PAC 文件并配置 ISE 服务器进行环境数据下载
```
cts import-pac <PAC文件名称> password <密码>
aaa-server <服务器组名称> protocol radius
aaa-server <服务器组名称> host <ISE主机IP> <密钥>
cts server-group <服务器组名称>
```
2. 启用 SXP 对等体连接并配置基于安全组的策略
```
cts sxp enable
cts sxp connection peer <对等体IP地址> password default mode peer speaker
access-list <ACL名称> permit ip object-group-security <源组> any object-group-security <目的组>
```
3. 配置安全组标记 (SGT) 以及接口策略
```
interface <接口名称>
cts manual
propagate sgt
policy static sgt <SGT编号> trusted
cts role-based sgt-map <IP地址> sgt <SGT编号>
```

### Cisco Umbrella

##### 配置 Umbrella 连接器 (Configure the Umbrella Connector)

1. 启用 DNS 查找、配置 API 凭证及定义检查策略
```
dns domain-lookup <接口名称>
umbrella-global
token-request-credential api-key <API密钥> secret <安全密钥>
policy-map type inspect dns <策略名称>
parameters
umbrella [tag <标签名称>]
dnscrypt
```
2. 匹配 Umbrella 流量并应用自定义检查排除策略
```
object-group service <服务对象组名称>
service-object udp destination eq domain
access-list <ACL名称> extended permit object-group <服务对象组名称> any any
class-map <类映射名称>
match access-list <ACL名称>
policy-map <策略名称>
class <类映射名称>
inspect dns <DNS检查策略名称>
```

## 连接管理与威胁检测 Connection Management and Threat Detection

### 连接设置 Connection Settings

#### 防御 SYN 泛洪 DoS 攻击 (TCP 拦截)

1. 创建类映射和策略映射以设置半连接限制及 SYN-cookie
```
class-map <类映射名称>
match access-list <访问控制列表名称>
policy-map <策略映射名称>
class <类映射名称>
set connection embryonic-conn-max <最大连接数>
set connection per-client-embryonic-max <最大连接数>
set connection syn-cookie-mss <MSS大小>
```
2. 查看并清除 TCP 拦截的统计信息
```
show threat-detection statistics top tcp-intercept [all | detail]
clear threat-detection statistics tcp-intercept
```

#### 自定义异常 TCP 数据包处理 (TCP 映射与 TCP 标准化)

1. 创建 TCP 映射并定义异常处理行为（如紧急标志处理）
```
tcp-map <TCP映射名称>
urgent-flag {allow | clear}
exceed-mss {allow | drop}
invalid-ack {allow | drop}
示例：
tcp-map tmap
urgent-flag allow
```
2. 将 TCP 映射应用于策略映射中
```
class-map urg-class
match port tcp range ftp-data telnet
policy-map pmap
class urg-class
set connection advanced-options tmap
service-policy pmap global
```

##### 配置特定流量类的连接设置 Configure Connection Settings for Specific Traffic Classes

1. 设置最大并发连接数与半连接数
```
set connection conn-max <数量>
set connection embryonic-conn-max <数量>
示例：set connection conn-max 1000 embryonic-conn-max 3000
```
2. 设置连接超时时间及死连接检测 (DCD)
```
set connection timeout idle hh:mm:ss [reset]
set connection timeout embryonic hh:mm:ss
set connection timeout half-closed hh:mm:ss
set connection timeout dcd
示例：set connection timeout idle 2:0:0 embryonic 0:40:0 half-closed 0:20:0 dcd
```
3. 配置高级绕过与流卸载
```
set connection advanced-options tcp-state-bypass
set connection advanced-options sctp-state-bypass
set connection advanced-options flow-offload
```

### 威胁检测 Threat Detection

#### 基础与高级威胁检测统计 (Basic and Advanced Threat Detection Statistics)

1. 启用基础威胁检测并自定义特定事件（如 DoS 攻击）的丢弃速率
```
threat-detection basic-threat
threat-detection rate {dos-drop | acl-drop | fw-drop | 等} rate-interval <时间间隔> average-rate <平均速率> burst-rate <突发速率>
示例：threat-detection rate dos-drop rate-interval 600 average-rate 60 burst-rate 100
```
2. 启用高级统计功能（包括主机及 TCP 拦截统计）
```
threat-detection statistics
threat-detection statistics host [number-of-rate {1 | 2 | 3}]
threat-detection statistics tcp-intercept [rate-interval <分钟数>] [burst-rate <突发速率>] [average-rate <平均速率>]
示例：threat-detection statistics tcp-intercept rate-interval 60 burst-rate 800 average-rate 600
```

#### 扫描威胁检测 (Scanning Threat Detection)

1. 启用扫描威胁检测与自动弃信功能（支持配置例外网段）
```
threat-detection scanning-threat [shun [except {ip-address <IP地址> <掩码> | object-group <网络对象组ID>}]]
示例：threat-detection scanning-threat shun except ip-address 10.1.1.0 255.255.255.0
```
2. 设置扫描威胁事件触发速率
```
threat-detection rate scanning-threat rate-interval <时间间隔> average-rate <平均速率> burst-rate <突发速率>
示例：threat-detection rate scanning-threat rate-interval 1200 average-rate 10 burst-rate 20
```

#### VPN 服务威胁检测 (Threat Detection for VPN Services)

1. 启用对 VPN 认证失败、异常连接及无效访问的检测
```
threat-detection service remote-access-authentication hold-down <分钟数> threshold <失败次数>
threat-detection service remote-access-client-initiations hold-down <分钟数> threshold <发起次数>
threat-detection service invalid-vpn-access
```
2. 手动解除限制或重置计数器
```
no shun <IP地址>
clear threat-detection service
```

