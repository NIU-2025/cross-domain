# Cross-Domain Sharing Demo

## 一、启动前准备

### 1. 环境依赖

- Python 3.8+（推荐 3.11）
- Node.js 18+（仅前端 Vite 方式需要）
- MySQL 5.7+ / 8.x
- Ganache（本地以太坊测试链）
- MetaMask 浏览器插件（用于钱包交互）

### 2. 数据库初始化

1. 启动 MySQL，使用 root 用户创建数据库：

```sql
CREATE DATABASE cross_domain_db DEFAULT CHARACTER SET utf8mb4;
```

2. 在 `cross_domain_db` 中创建用户表与域表（结构需与 `backend/database.py` 查询字段匹配）：

```sql
-- 用户表（需包含 database.py 中用到的字段）
CREATE TABLE users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_uid VARCHAR(64) NOT NULL,
    wallet_address VARCHAR(64) NOT NULL,
    abe_attributes VARCHAR(255) NOT NULL
);

-- 域信息表
CREATE TABLE domains (
    id INT AUTO_INCREMENT PRIMARY KEY,
    domain_name VARCHAR(64) NOT NULL
);
```

### 3. 区块链网络

1. 启动 Ganache，默认监听 `http://127.0.0.1:7545`。
2. 将 `contracts/DelegationChain.sol` 部署到 Ganache（可用 Remix），记录部署后的合约地址。
3. 将合约地址填入 [config.py](file:///d:/AI_code/cross-domain-sharing-demo/backend/config.py) 的 `CONTRACT_ADDRESS`。

### 4. 配置 `backend/config.py`

根据实际情况修改 [config.py](file:///d:/AI_code/cross-domain-sharing-demo/backend/config.py)：

- `MYSQL_*`：数据库连接信息（默认 root / 123456）
- `GANACHE_URL`：Ganache 地址（默认 `http://127.0.0.1:7545`）
- `CONTRACT_ADDRESS`：部署后的合约地址
- `DOMAIN_CONFIG`：各域的私钥与地址（对应 Ganache 中的账号）

## 四、后端启动

1. 安装 Python 依赖：

```bash
cd backend
pip install -r requirements.txt
```

> 注意：`requirements.txt` 中未包含 `flask-cors` 与 `requests`，但代码实际已使用，需手动补充安装：

```bash
pip install flask-cors requests
```

2. 启动 CSP 云存储服务（端口 8000）：

```bash
python services/csp_storage_server.py
```

3. 新开一个终端，启动多域交互服务（端口 5000）：

```bash
python services/domain_server.py
```

启动成功后，两个后端服务分别监听 `8000` 和 `5000`。

> 后端服务之间通过 HTTP 互调：`domain_server.py` 会把密文包 POST 到 `http://127.0.0.1:8000/api/csp/upload`，解密时再 GET 下载。因此 CSP 服务必须先于主服务启动。

## 五、前端启动

### 方式一：直接打开（推荐，当前可用的方式）

直接用浏览器打开：

```
frontend/public/index.html
```

该页面通过 CDN 引入 Vue3 / Axios / TailwindCSS，前端请求地址写死为 `http://127.0.0.1:5000/api/domain`，无需额外构建。

### 方式二：Vite 开发服务器（当前为半成品）

`frontend/src/` 目录下是 Vue3 + Vite 项目，但 `src/views/*.vue`、`api.js`、`metamask.js` 等均为占位内容，且缺少根目录 `index.html` 入口，暂无法作为完整应用运行。如需使用：

```bash
cd frontend
npm install
npm run dev
```

Vite 默认端口为 `3000`（见 [vite.config.js](file:///d:/AI_code/cross-domain-sharing-demo/frontend/vite.config.js)）。

## 六、完整业务流程

1. **Domain A（数据共享）**：DO 填写明文与访问策略，后端 CP-ABE 加密 → 上传 CSP → 链上 `mintRootToken` 铸造根 Token。
2. **Domain B（跨域委托）**：DS_B 基于父 Token 调用 `delegateToken`，生成挂载 parentHash 的子 Token。
3. **Domain C（访问解密）**：DU 提交钱包地址 + Token + Data ID，后端 `verifyChain` 链上校验 → 从 CSP 下载密文 → 数据库查询用户属性 → CP-ABE 解密。
4. **撤销与溯源**：通过 `revokeToken` 主动撤销凭证；通过 `traceChain` 沿 parentHash 回溯完整授权链路。

## 七、常见问题

- **`No module named 'flask_cors'`**：执行 `pip install flask-cors`（依赖未写入 requirements.txt）。
- **无法连接 Ganache**：确认 Ganache 已启动且 `GANACHE_URL` 正确。
- **合约地址无代码**：`chain_client.py` 会校验合约代码，需确认合约已成功部署且 `CONTRACT_ADDRESS` 正确。
- **解密失败 / 越权**：确认用户 `abe_attributes` 中包含策略要求的属性（如 `DomainC_Doctor`）。
- **数据库连接失败**：确认 MySQL 已启动、库表已创建、账号密码正确，可运行 `python database.py` 自测连接。
