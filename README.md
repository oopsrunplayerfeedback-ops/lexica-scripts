# LEXICA Scripts — website tĩnh (GitHub + Cloudflare Workers)

Bản làm lại hoàn toàn từ blog Blogger cũ, theo mô hình chủ đề trụ cột (pillar + cluster):

- **6 trụ cột + 1 mục mẫu tin nhắn**, mỗi mục có một trang tổng hợp liên kết tới mọi bài trong mục:
  `/dating/`, `/work/`, `/social-life/`, `/charisma/`, `/psychology/`, `/culture/`, `/messages/`.
- **URL gọn theo chủ đề**: `/dating/the-texting-anxiety-reset/`.
- **Mọi URL Blogger cũ chuyển hướng 301** sang URL mới (591 quy tắc trong `public/_redirects`):
  - 540 URL bài, 17 URL trang, URL nhãn `/search/label/…` và lưu trữ tháng `/2026/11/`.
  - Bài ngắn đã gộp chuyển tới đúng mục `#…` trong bài hướng dẫn.
  - Đối chiếu đầy đủ ở `tools/url-map.csv`.
- Không ảnh, nhẹ: mỗi trang khoảng 20 KB từ máy chủ của bạn.

## Cấu trúc

| Thư mục / file | Nội dung |
|---|---|
| `public/` | Website hoàn chỉnh. |
| `wrangler.jsonc` | Cấu hình Cloudflare Workers (file tĩnh + bộ đếm người truy cập). |
| `worker/index.js` | Mã nhỏ: bộ đếm "online now / visitors today" (`/api/…`) và kiểm tra hẹn giờ đăng bài mỗi 15 phút. |
| `worker/feedback.js`, `worker/feedback-mail.js` | Góp ý của người đọc: API `/api/feedback`, kho lưu và email báo về Gmail (xem mục "Góp ý của người đọc"). |
| `POSTING-SCHEDULE.txt` | Lịch bài hẹn giờ và bản nháp (tự tạo mỗi lần build). |
| `src/url-lock.json` | Khóa URL: bài đã có URL thì giữ nguyên dù sau này đổi tiêu đề. **Luôn commit file này.** |
| `src/pillars.json` | **Cấu trúc chủ đề**: tên, mô tả, quy tắc xếp bài vào trụ cột. |
| `content/pillars/*.html` | **Nội dung 7 trang trụ cột** (bản nháp tiếng Anh; dấu `<!--list:…-->` tự chèn danh sách bài). |
| `content/posts/`, `content/pages/` | Nơi viết bài và trang mới. |
| `src/merge-plan.json` | Kế hoạch gộp bài ngắn. |
| `source/` | Dữ liệu gốc từ Blogger (`feed.atom`, `live-posts.json`). |
| `tools/build.py` | Dựng lại toàn bộ `public/`. |

## Mô hình SEO đã áp dụng

- **Cụm chủ đề (hub & spoke)**:
  - Trang trụ cột liên kết tới mọi bài trong mục, chia theo nhóm tình huống.
  - Mỗi bài liên kết ngược về trụ cột (breadcrumb và nút "← tất cả bài"), có 4 bài liên quan và bài trước/sau trong cùng mục.
- **Dữ liệu có cấu trúc**:
  - Bài: BlogPosting, BreadcrumbList, FAQPage khi bài có mục hỏi đáp.
  - Trang trụ cột: CollectionPage và ItemList.
  - Trang chủ: WebSite có SearchAction và Organization.
- **Tín hiệu tin cậy**: hộp tác giả, trang Editorial Standards, ngày cập nhật, About và Contact.
- **Sẵn sàng cho tìm kiếm AI**: ô "In short" trả lời ngắn ở đầu bài, `llms.txt` liệt kê chủ đề và bài sâu nhất.
- **Kỹ thuật**: canonical khớp URL, sitemap chỉ chứa URL trả 200, 404 đúng mã, trang tìm kiếm noindex, CSS nén.

## Bước 1 — Đẩy lên GitHub

```bash
git init -b main && git add . && git commit -m "LEXICA Scripts static site"
git remote add origin https://github.com/<tên-bạn>/lexica-scripts.git
git push -u origin main
```

## Bước 2 — Tạo Worker trên Cloudflare

1. dash.cloudflare.com → **Workers & Pages** → **Create** → tab **Workers** → **Import a repository** → chọn repo.
2. Cloudflare tự đọc `wrangler.jsonc`. **Build command:** `python3 tools/build.py`. **Deploy command:** `npx wrangler deploy` (mặc định).
   Nhờ build command này, mỗi lần bạn sửa hoặc thêm bài trên GitHub, Cloudflare tự dựng lại trang. Bạn không cần cài Python trên máy.
3. Sau khi deploy xong có địa chỉ thử dạng `lexica-scripts.<tên>.workers.dev`. **Xem thử ở đây trước.**
4. Mỗi lần push lên `main`, Cloudflare tự deploy lại.

Thử trên điện thoại:

- trang chủ và 7 trang trụ cột, vài bài
- một URL Blogger cũ (phải chuyển sang URL mới), một URL cũ đã gộp (phải nhảy đúng mục)
- `/search/label/Dating`, `/p/about-us.html`
- một URL sai (phải ra trang 404)
- tìm kiếm

## Bước 3 — Chỉ chuyển tên miền khi đã sẵn sàng

- [ ] Chạy `python3 tools/fetch_live.py` rồi `python3 tools/build.py` lần cuối, nếu còn đăng bài trên Blogger.
- [ ] Đã thay tiểu sử tác giả và đọc lại trang Editorial Standards.
- [ ] Đã xem kỹ địa chỉ `workers.dev`.

Khi chuyển: Worker → **Settings** → **Domains & Routes** → **Add** → **Custom domain** → `www.lexicascripts.com` (tên miền phải đang dùng DNS của Cloudflare). Sau đó:

1. Search Console: gửi `sitemap.xml` và `sitemap-pages.xml`. Đây là thay đổi URL toàn site, nên thứ hạng có thể dao động vài tuần. Giữ nguyên `_redirects` ít nhất một năm, tốt nhất là giữ mãi. Theo dõi báo cáo Lập chỉ mục và Trang.
2. GA4 (`G-M18BT8ZVMW`) và AdSense (`ca-pub-2769577563100568`) đã gắn sẵn. Trang tìm kiếm và trang 404 không có mã AdSense.
3. **Chưa xóa blog Blogger** cho đến khi mọi thứ ổn định. Sau khi tên miền trỏ sang site mới, nếu cần lấy bài từ Blogger thì dùng `python3 tools/fetch_live.py --base https://<tên-blog>.blogspot.com`.

## Đăng bài tự động (hẹn giờ) — giống Lucky Almanac

Bạn viết sẵn nhiều bài, mỗi bài ghi một ngày giờ đăng. Website tự hiện từng bài khi đến giờ, bạn không cần làm gì thêm.

Đã có sẵn **30 bài hẹn giờ** (theo bộ từ khóa trong master blueprint), mỗi ngày một bài lúc 09:00 từ 08/12/2026 đến 06/01/2027. Danh sách nằm trong `POSTING-SCHEDULE.txt`.

### Bật tự động một lần (5 phút)

1. **Tạo Deploy Hook.** Cloudflare → **Workers & Pages** → `lexica-scripts` → **Settings** → **Builds** → **Deploy Hooks** → đặt tên (ví dụ `auto-publish`), nhánh `main` → **Create** → copy URL vừa tạo.
2. **Lưu URL thành secret.** Cùng Worker đó → **Settings** → **Variables and Secrets** → **Add**:
   - Type: **Secret**
   - Name: `DEPLOY_HOOK_URL`
   - Value: URL vừa copy
   - → **Deploy**

   Phải chọn **Secret**, đừng chọn Text, vì loại Text sẽ bị xóa mỗi lần build.
3. Xong. Cứ **15 phút**, Worker đọc `next-publish.json`, file mà bộ build tự ghi giờ của bài hẹn kế tiếp. Khi đã đến giờ, Worker gọi Deploy Hook để Cloudflare build lại.
   - Bài thường hiện sau giờ hẹn khoảng **3–20 phút**.
   - Mỗi giờ hẹn chỉ build một lần. Nếu build lỗi, sau 1 giờ Worker thử lại, tối đa 3 lần.
   - Khác với Lucky Almanac, cách này không dùng GitHub Actions, nên không bị lỡ vì GitHub chạy trễ hay bỏ lượt.
   - Xem nhật ký: Worker → **Logs**, dòng `auto-publish: …`.

Chưa có secret thì mọi thứ vẫn chạy, chỉ là bài hẹn giờ sẽ hiện ở lần build kế tiếp, tức lần bạn commit tiếp theo.

### Viết bài mới

1. Trên GitHub mở `content/posts/` → **Add file** → **Create new file**. Có thể làm cả trên điện thoại.
2. Đặt tên file bằng chữ thường không dấu, nối bằng gạch ngang.
   - Nên bắt đầu bằng ngày cho dễ tìm, ví dụ `2026-12-20-say-no-friend-money.md`. Nếu có ngày ở đầu, nhớ ghi `slug:`.
   - Không có `slug:` thì **tên file chính là địa chỉ bài**.
3. Chép mẫu từ `content/posts/_template.md` (viết **Markdown**, giống Lucky Almanac). Mẫu HTML cũng có, là `_template.html`.

```
---
title: "How to Say No to a Friend Who Keeps Borrowing Money"
date: 2026-12-20 09:00
section: social-life
slug: say-no-friend-money
description: "Một hai câu tóm tắt, dưới 160 ký tự."
draft: false
---

Đoạn đầu: trả lời ngắn, có câu mẫu chính (thành ô "In short").

## Scripts

> Câu mẫu. Mỗi dòng > có nút Copy.
```

| Dòng | Ý nghĩa |
|---|---|
| `title` | Tiêu đề, nên dưới 60 ký tự. |
| `date` | Ngày giờ đăng, **giờ Hàn Quốc**: `2026-12-20 09:00`. Chỉ ghi ngày (`2026-12-20`) thì bài hiện ngay sau 0 giờ hôm đó. Cũng nhận kiểu Lucky Almanac: `publishedAt: "2026-12-20T09:00:00+09:00"`. |
| `section` | Một trong: `dating`, `work`, `social-life`, `charisma`, `psychology`, `culture`, `messages`. |
| `slug` | Không bắt buộc: địa chỉ `/section/slug/`. **Không đổi sau khi đã đăng.** |
| `description` | Không bắt buộc: mô tả trên Google. Không có thì lấy từ đoạn đầu. |
| `draft` | `true` = bản nháp, không bao giờ hiện. `false` = đăng, hoặc hẹn giờ nếu `date` ở tương lai. |
| `updated` | Không bắt buộc, chỉ dùng khi sửa thật sự một bài đã đăng. Ngày tương lai sẽ chờ đến giờ mới có hiệu lực. |

Viết thân bài: `## Tiêu đề phụ`, `### Câu hỏi?`, đoạn văn cách nhau một dòng trống, `- danh sách`, `1. danh sách số`, `> câu mẫu`, `**đậm**`, `*nghiêng*`, `[chữ](/work/)`, bảng `| a | b |`.

4. Bấm **Commit changes**. Đến giờ, bài tự có:
   - đường dẫn sạch, breadcrumb, bài liên quan
   - một dòng trong trang trụ cột
   - tìm kiếm, sitemap, feed
   - schema FAQ, khi có từ 2 câu hỏi trở lên dưới mục "Frequently asked questions"

### Nháp, hẹn giờ, gỡ bài

- **Hẹn giờ**: `draft: false` và `date` ở tương lai. Bài ẩn hoàn toàn, không có trên trang, sitemap hay tìm kiếm, cho tới giờ hẹn.
- **Nháp**: `draft: true`. Không bao giờ hiện, kể cả khi đã qua ngày.
- **Gỡ một bài đã đăng**: đổi sang `draft: true` rồi commit.
- **Hẹn giờ cập nhật bài cũ**: trong `content/upgrades/`, đặt `updated: 2026-12-24 09:00`. Bản cũ vẫn hiện tới giờ đó, sau đó tự thay bằng bản mới. File nâng cấp cũng viết được bằng Markdown (`.md`).
- **Lịch đăng**: mỗi lần build, file `POSTING-SCHEDULE.txt` liệt kê bài hẹn giờ, bản cập nhật hẹn giờ và bản nháp. Log build trên Cloudflare in một dòng tóm tắt, ví dụ `Posts: 3 new post(s) published, 1 draft(s), 12 scheduled; next at Tue, Dec 22, 2026 09:00 Korea time`.
- **Xem trước website ở một ngày khác** (máy có Python): `BLOG_NOW="2027-01-01 09:00" python3 tools/build.py`.
- **Bài có lỗi** (thiếu tiêu đề, sai ngày, sai `section`, trùng địa chỉ, gần như trống): build **dừng lại** và log Cloudflare ghi rõ tên file cùng lỗi. Website giữ nguyên bản cũ. Lỗi trong bản nháp chỉ là cảnh báo.

### Mở rộng hoặc sửa một bài đã có

- **Bài đã nâng cấp** (có file trong `content/upgrades/`): sửa file đó trên GitHub, đổi `updated:` sang ngày hôm nay, rồi commit.
- **Bài chưa có file nâng cấp**: tạo file mới trong `content/upgrades/` theo `_template.html`. `path:` là URL Blogger cũ của bài; tra trong `tools/url-map.csv`.
- **Bài viết mới**: sửa thẳng file trong `content/posts/`, thêm `updated:` nếu là thay đổi thật.

### URL luôn được giữ ổn định

- **Đổi tiêu đề không làm đổi URL**, nhờ `src/url-lock.json`. Luôn commit file này.
- **Muốn đổi URL hoặc chuyển chủ đề**: thêm `slug: ten-moi` và/hoặc `section: work` rồi commit. Bộ build tự tạo 301 từ URL cũ và **ghi vĩnh viễn** vào `src/url-lock.json` (mục `moved`), nên chuyển hướng vẫn còn sau mọi lần build kế tiếp. Đổi nhiều lần cũng được: mọi URL cũ đều chuyển thẳng về URL mới nhất. Bài bị gộp hoặc gỡ cũng tự giữ 301 từ URL sạch cũ.
- Vì `src/url-lock.json` giữ cả lịch sử chuyển hướng, **không xóa hoặc sửa tay file này**. Nếu build trên Cloudflare tạo chuyển hướng mới, hãy chạy build trên máy rồi commit file này (hoặc giữ dòng `slug:` trong bài, để lần build nào cũng tạo lại được).
- **Đổi tên file bài mới không có `slug:`** sẽ đổi địa chỉ. Khi đó thêm `redirect_from: /chu-de/ten-cu/` để link cũ không hỏng. Dòng này cũng dùng được khi xóa một bài và muốn chuyển người đọc sang bài khác.

## Gộp bài mỏng (bản 12/2026)

- Kế hoạch gộp nằm ở `src/merge-plan.json`. Bạn có thể sửa tiêu đề, đoạn giới thiệu hoặc chuyển bài giữa các nhóm rồi build lại.
  - `into`: bài ngắn thành một mục mới ở cuối một bài dài sẵn có.
  - `clusters`: nhiều bài ngắn thành một bài hướng dẫn chung, nằm ở URL của bài đầu tiên (`host`), có tiêu đề và giới thiệu mới.
- Mỗi URL cũ đã gộp được chuyển hướng 301 tới đúng mục (`/chu-de/bai-huong-dan/#ten-bai-cu`). Mọi liên kết nội bộ tới URL cũ cũng được tự sửa.
- Danh sách đối chiếu cũ → mới: `tools/merge-report.csv`.
- `keep_for_expansion`: bài ngắn chưa gộp, nên viết dài thêm.
- `retire`: bài trùng chủ đề với một bài tốt hơn. Bài bị gỡ và URL chuyển hướng 301 sang bài kia (bản 12/2026 gỡ 40 bài trùng).

## Tác giả, liên hệ và tiêu chuẩn biên tập

Google yêu cầu thông tin tác giả phải rõ ràng và chính xác. Bài nào cũng cần có dòng tên tác giả dẫn tới trang giới thiệu tác giả. Google cũng coi việc bịa tên, ảnh hay bằng cấp của tác giả là lừa dối. Vì vậy mọi thông tin dưới đây đều chỉ dựa trên sự thật.

| Ở đâu | Nội dung |
|---|---|
| Đầu `tools/build.py` | `AUTHOR_NAME`, `AUTHOR_ROLE`, `AUTHOR_BIO`, `CONTACT_EMAIL`: sửa một chỗ, cả site đổi theo. |
| `/author/the-verbal-architect/` (`content/pages/author.html`) | Trang tác giả: bút danh, nghề dạy tiếng Nhật, chủ đề, cách làm bài, giới hạn, liên hệ. Có schema ProfilePage và Person. |
| Mỗi bài | Dòng "By The Verbal Architect" cạnh ngày đăng, hộp tác giả cuối bài. Schema `author.url` trỏ về trang tác giả. |
| `/about/` (`content/upgrades/page-about.html`) | Viết lại: LEXICA là gì, 7 mục, cách dựng một bài, ai đứng sau. |
| `/contact/` (`content/upgrades/page-contact.html`) | Viết lại: nút gửi email, nên viết về gì, quyền riêng tư. Không hứa "trả lời trong 24–48 giờ" nữa. |
| `/editorial-standards/` | Thêm 3 mục: Ai viết, Cách dùng công cụ AI, Ví dụ là minh họa. |

- **Công khai việc dùng AI.** Google khuyên nên nói rõ khi AI hoặc tự động hóa tạo ra phần lớn nội dung. Câu chữ trên site là: "AI giúp soạn nháp, tác giả đọc, sửa, kiểm tra từng bài và chịu trách nhiệm". Vì vậy **hãy thật sự đọc lại bài trước khi đăng**.
- **Đổi tiêu đề ví dụ.** Các mục "A real example" trong 84 bài đã đổi thành "Example: how it plays out", vì đó là tình huống minh họa chứ không phải chuyện có thật. Khi bạn thêm chuyện thật từ lớp học của mình, có thể ghi rõ "from my classroom".
- **Muốn dùng tên thật:** đổi `AUTHOR_NAME`, rồi sửa tiêu đề và đoạn đầu trong `content/pages/author.html`. Giữ nguyên `AUTHOR_URL`, hoặc thêm `redirect_from` nếu đổi.

### Nhận thư liên hệ về Gmail (Cloudflare Email Routing, miễn phí)

Địa chỉ hiện trên site: `theverbalarchitect@lexicascripts.com`. Cloudflare chuyển mọi thư gửi tới địa chỉ này sang Gmail của bạn. Người đọc không thấy địa chỉ Gmail riêng.

Cần làm trước: tên miền `lexicascripts.com` phải dùng DNS của Cloudflare. Đây cũng là bước bắt buộc để gắn tên miền vào Worker.

1. Cloudflare → chọn `lexicascripts.com` → **Email** → **Email Routing** → **Get started / Enable**.
2. **Custom address**: `theverbalarchitect`. **Destination**: Gmail của bạn → **Save**.
3. Mở Gmail, bấm link xác minh Cloudflare vừa gửi.
4. Cloudflare hỏi thêm bản ghi DNS (MX, TXT) → **Add records automatically**.
   - Nếu tên miền đang có bản ghi MX cũ (của Zoho, Google Workspace hay nhà đăng ký tên miền), Cloudflare sẽ báo. Chỉ xóa nếu bạn không dùng hộp thư đó.
5. Thử: gửi một thư từ địa chỉ email khác tới `theverbalarchitect@lexicascripts.com` → thư phải về Gmail. Nếu không thấy, kiểm tra thư mục Spam.
6. Nên bật **Catch-all** → chuyển cũng về Gmail, để thư gửi nhầm như `hello@lexicascripts.com` hay `contact@lexicascripts.com` vẫn tới được.

**Trả lời bằng địa chỉ tên miền** (không bắt buộc): Gmail → **Cài đặt** → **Tài khoản và nhập** → **Gửi thư bằng địa chỉ** → **Thêm địa chỉ email khác** → điền `theverbalarchitect@lexicascripts.com`.

- SMTP: `smtp.gmail.com`, cổng `587`, TLS.
- Tên đăng nhập: Gmail của bạn.
- Mật khẩu: **mật khẩu ứng dụng** (App password) của Google. Phải bật xác minh 2 bước mới tạo được.
- Google gửi mã xác nhận tới địa chỉ tên miền, mã này sẽ về Gmail qua bước trên.

Nếu thư trả lời hay vào Spam của người nhận, thêm vào bản ghi TXT SPF đang có của tên miền phần `include:_spf.google.com`. Nên giữ một bản ghi SPF duy nhất.

## Hệ thống trong mỗi bài

- Breadcrumb: Trang chủ › Chủ đề › Bài; huy hiệu chủ đề, ngày đăng, thời gian đọc.
- 4 bài liên quan (cùng chủ đề, gần nội dung nhất), bài trước/sau trong chủ đề.
- Trang trụ cột `/<chủ-đề>/` liệt kê mọi bài trong mục; `/archive/` liệt kê toàn bộ theo chủ đề.
- Tìm kiếm tại `/search/` chạy hoàn toàn trên trình duyệt (`search-index.json`).
- Ô "In short" ở đầu bài (lấy từ đoạn `lexica-excerpt`), nút Copy cạnh mỗi câu mẫu, hộp tác giả.
- Schema FAQPage tự tạo khi bài có mục FAQ / Common Questions.
- Tiêu đề viết HOA toàn bộ được tự chuyển sang dạng Title Case (giữ nguyên AI, DM, B2B…).

## Ghi chú kỹ thuật

- Không ảnh: `IMAGES = False` trong `tools/build.py` bỏ mọi ảnh khỏi bài (ảnh cũ chỉ lặp lại câu mẫu đã có trong bài). Website nặng khoảng 8 MB thay vì 45 MB; một bài tải khoảng 20 KB từ máy chủ của bạn. Khi chia sẻ lên mạng xã hội, mọi trang dùng chung một ảnh xem trước nhỏ `/assets/og-default.jpg` (34 KB). Muốn bật lại ảnh: đặt `IMAGES = True`, chạy `python3 tools/download_images.py` rồi build. Danh sách ở `tools/image-failures.txt`.
- Tìm kiếm: tìm được cả tiêu đề cũ của bài đã gộp và mở thẳng đúng mục.
- Quảng cáo: hiện chỉ gắn mã tải AdSense (như theme cũ). Muốn tắt tạm: đặt `ENABLE_ADS = False` trong `tools/build.py` rồi build lại.
- Thiếu dấu `/` cuối (ví dụ `/dating/bai`) Cloudflare tự chuyển sang `/dating/bai/`. Liên kết nội bộ và canonical luôn có `/`.

## Đồng bộ bài mới từ Blogger

`python3 tools/fetch_live.py` tải toàn bộ bài đang có trên Blogger vào `source/live-posts.json`. Khi build, bài nào chưa có trong bản sao lưu `source/feed.atom` sẽ tự được thêm vào. Bản hiện tại đã gồm đủ 540 bài (34 bài tháng 11–12 lấy trực tiếp từ trang). Sau khi tên miền đã trỏ sang site mới, thêm `--base https://<tên-blog>.blogspot.com`.

## Giao diện sáng / tối

- Nút ☀/☾ cạnh ô tìm kiếm đổi nền sáng/tối, giống Lucky Almanac. Lựa chọn được nhớ trên máy người đọc; lần đầu vào, trang theo cài đặt sáng/tối của điện thoại hay máy tính.
- Màu nền sáng nằm trong `src/theme.css` (phần `LIGHT THEME`). Thanh chủ đề dùng icon nét mảnh (`ICON_PATHS` trong `tools/build.py`) thay cho emoji để hiển thị giống nhau trên mọi máy.

## Bộ đếm người online và lượt truy cập trong ngày

Chân mỗi trang hiện dòng "● 12 online now · 845 visitors today".

- **Chỉ hiện khi đông khách**: nút đếm chỉ hiện khi trong ngày đã có từ **200** lượt khách trở lên. Ngày ít khách thì nút ẩn, nhưng việc đếm vẫn chạy bình thường.
  - Muốn đổi ngưỡng: sửa `visitorCounterShowFrom` trong `site.config.json` (ở thư mục gốc repo) → Commit → Push. Đặt `0` để luôn hiện.
  - Trang Privacy Policy tự cập nhật theo con số này mỗi lần build.
- **Online now**: số người có trang đang mở trong 3 phút gần nhất. Trình duyệt hỏi máy chủ mỗi phút một lần, chỉ khi tab đang mở trên màn hình.
- **Visitors today**: số người khác nhau đã vào trong ngày. Ngày được tính lại từ 0 lúc nửa đêm giờ Hàn Quốc. Muốn đổi múi giờ, sửa `TZ_OFFSET_MIN` trong `worker/index.js`.
- **Ẩn danh**:
  - Không cookie, không lưu IP.
  - Mỗi người được tính bằng một mã băm một chiều, tạo từ IP, trình duyệt và một khóa ngẫu nhiên đổi mỗi ngày. Dữ liệu tự xóa sau 2 ngày.
  - Trang Privacy Policy đã có thêm mục "Visitor counter" giải thích điều này.
- **Hạn chế**:
  - Nhiều người dùng chung một mạng và cùng một loại trình duyệt có thể chỉ được tính là 1.
  - Đây là con số để hiển thị cho vui, không thay cho GA4.
  - Bot không chạy JavaScript sẽ không được tính.
- **Xem số liệu**: mở `https://www.lexicascripts.com/api/stats`. Kết quả có cả `total`, tức tổng lượt khách theo ngày cộng dồn.
- **Nếu máy chủ đếm gặp lỗi** hoặc hết hạn mức miễn phí, dòng đếm tự ẩn đi. Website vẫn chạy bình thường.

## Góp ý của người đọc (/feedback/)

Người đọc gửi góp ý ngay trên site. Góp ý được lưu trên Cloudflare và gửi về Gmail của bạn. Bạn xem và quản lý ở trang quản lý riêng. Form chỉ có tiếng Anh. Trang quản lý và email báo về bằng tiếng Việt.

- **Trang góp ý**: `https://www.lexicascripts.com/feedback/`. Trang này có `noindex` và không gắn quảng cáo.
  - Có link "Send feedback" ở chân mọi trang và nút "Send feedback" ở trang Contact.
  - Link "Report a mistake" trong hộp tác giả của mỗi bài mở form với loại "Mistake or problem" chọn sẵn. Ô "Page" tự điền địa chỉ bài người đọc vừa xem.
  - Không có nút nổi và không thêm JS vào các trang khác. JS của form (`src/feedback.js`, khoảng 3 KB) chỉ tải ở trang `/feedback/`.
- **Trang quản lý**: `https://www.lexicascripts.com/admin/feedback/`, mật khẩu là secret `ADMIN_KEY`.
  - Lọc theo trạng thái hoặc loại, tìm kiếm, đánh dấu Đã xem / Đã xử lý, ghi chú riêng, xóa.
  - "Tải CSV (Excel)", "✉ Trả lời" (khi người gửi để lại email), "✉ Gửi thư thử".
  - Google không lập chỉ mục trang này (`robots.txt`, `X-Robots-Tag`, `noindex`).
- **Mỗi góp ý lưu**: loại (lỗi / đề xuất / khen), chủ đề, nội dung, trang, link ảnh chụp, email hoặc tên (không bắt buộc), trình duyệt, quốc gia, thời gian.
  - **Không lưu IP.** IP chỉ được băm một chiều và giữ 1 giờ để chống spam.
  - Trang Privacy Policy đã có thêm mục "Feedback form" giải thích điều này.
- **Chống spam**: tối đa 5 góp ý / 10 phút mỗi kết nối, có ô bẫy bot ẩn, chỉ nhận gửi từ chính site, nội dung tối đa 10.000 ký tự.
- **Mã nguồn**:
  - `worker/feedback.js`: API và kho lưu (Durable Object `FeedbackBox`, SQLite).
  - `worker/feedback-mail.js`: gửi email.
  - `src/feedback-admin.html`: trang quản lý.
  - `src/feedback.js`: form. Nội dung form, loại và chủ đề góp ý nằm trong `build_feedback()` ở `tools/build.py`.

### Bật một lần (5 phút)

Cần làm trước: Email Routing của `lexicascripts.com` đã bật và Gmail đã được xác minh (mục "Nhận thư liên hệ về Gmail" ở trên).

1. Commit và push. Cloudflare tự tạo kho lưu góp ý (migration `v2` trong `wrangler.jsonc`).
2. Cloudflare → **Workers & Pages** → `lexica-scripts` → **Settings** → **Variables and Secrets** → **Add**. Thêm 3 dòng, dòng nào cũng chọn Type **Secret**:
   - `ADMIN_KEY`: mật khẩu trang quản lý (tự đặt, dài, khó đoán).
   - `FEEDBACK_TO`: Gmail của bạn. Phải là địa chỉ đã **Verified** trong Email Routing → Destination addresses.
   - `FEEDBACK_FROM`: `feedback@lexicascripts.com` (bất kỳ địa chỉ nào thuộc `lexicascripts.com`).
   - → **Deploy**. Gõ đúng từng chữ.
3. Thử: mở `/feedback/`, gửi một góp ý → mở `/admin/feedback/`, đăng nhập → thấy góp ý. Bấm "✉ Gửi thư thử" → kiểm tra Gmail (cả mục Spam).

Gặp lỗi:

- Trang quản lý báo "Chưa đặt secret ADMIN_KEY": làm bước 2.
- Trang quản lý hiện dòng vàng "Chưa bật báo qua Gmail": thiếu hoặc gõ sai `FEEDBACK_TO` / `FEEDBACK_FROM`. Góp ý vẫn được lưu bình thường.
- "Gửi thư thử" thất bại: `FEEDBACK_TO` phải là Gmail đã Verified; `FEEDBACK_FROM` phải thuộc `lexicascripts.com`.
- Thư vào Spam: bấm "Không phải thư rác" một lần.

## Chi phí

- **File tĩnh** (mọi trang, CSS, JS) được phục vụ trực tiếp. Theo tài liệu Cloudflare, chúng không chạy Worker và không bị tính phí.
- **Bộ đếm** dùng Worker và Durable Object (SQLite), cả hai đều có trong gói Workers Free.
  - Gói miễn phí cho 100.000 lượt gọi Worker mỗi ngày.
  - Với khoảng 1.000 lượt xem mỗi ngày, bộ đếm dùng vài nghìn lượt.
  - Kiểm tra hẹn giờ 15 phút một lần chỉ thêm 96 lượt mỗi ngày.
  - Mỗi bài hẹn giờ tốn một lần build (khoảng 1 phút), rất xa hạn mức build miễn phí.
  - Nếu sau này lượng truy cập tăng mạnh (vài chục nghìn mỗi ngày), có thể tăng khoảng cách giữa các lần hỏi trong `src/site.js` (dòng `setInterval(ping, 60000)`).

## Nâng cấp nội dung bài cũ

Bản viết lại chi tiết của một bài cũ nằm ở `content/upgrades/<tên>.html`. Phần đầu file ghi `path:` (URL Blogger cũ của bài) và `updated:` (ngày cập nhật). Khi build, nội dung mới thay hẳn nội dung cũ. URL và các liên kết giữ nguyên, bài tự hiện ngày "Updated".

Đợt 1 (07/12/2026) đã nâng 12 bài ngắn lên khoảng 620–930 từ. Mỗi bài có tình huống, tâm lý người nghe, nhiều câu mẫu theo giọng, "What not to say", cách xử lý khi bị phản đối và FAQ.

