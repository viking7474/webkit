# Port WebKit của Safari 17.0 sang iOS 16.5 bằng GitHub Actions

Kế hoạch triển khai cho [đề bài R&D](../webkit.md) · 24/12/2026 · P0 đang thực hiện

**Mục tiêu đầu tiên** là tạo một bộ WebKit cùng revision cho `arm64`, đo được từng bước từ mã nguồn đến khi ứng dụng thử chạy trên iOS 16.5. GitHub Actions điều phối toàn bộ quá trình build. Chỉ mở công việc MobileSafari khi ứng dụng thử vượt G3 và G4.

**Toàn bộ job chạy trên máy GitHub cấp.** Có thể điều khiển từ Windows hoặc trình duyệt. Ubuntu xác minh mã nguồn, runner macOS chạy Xcode và trả về báo cáo cùng gói chưa ký khi build thành công. Không cần mua, thuê, đăng ký máy Mac hay cung cấp Apple ID cho CI.

**Cấu hình mặc định đã qua kiểm tra SDK** dùng `macos-26-intel`, Xcode 26.6 và SDK 26.5. Giữ cặp Xcode 16.4 và SDK 18.5 trên macOS 15 làm phương án đối chiếu. Chọn đích triển khai iOS 16.5 riêng. Đây là thí nghiệm tương thích với toolchain mới. Cặp Xcode 14.3.1 và SDK 16.4 của [Playground](https://github.com/Lessica/WebKitPlayground#compatibility) chỉ còn là mốc lịch sử. Chưa có bằng chứng WebKit 17 build hoặc chạy được trên máy đích.

**Bắt đầu** với [workflow chạy thủ công](../.github/workflows/webkit-build.yml). Chạy `sources`, sau đó `hosted-smoke` và `jsc17`. Chỉ chạy full build sau khi xem kết quả từng bước. Xem mục 3 để chọn cấu hình và mục 6 để đọc artifact.

## 1. Những gì đã xác minh

| Hạng mục | Kết quả và ý nghĩa |
| --- | --- |
| Repository hiện tại | [viking7474/webkit](https://github.com/viking7474/webkit), nhánh `main`. Chỉ đưa mã điều phối và tài liệu vào Git. Job macOS lấy WebKit từ upstream theo commit đã khóa. |
| Máy đích | Tạm lập kế hoạch cho iPhone X, iOS 16.5, slice `arm64` theo thông tin đã trao đổi. Cần xác nhận đây là máy thử, model identifier và build OS thực trước G0. Nếu dùng 16.5.1, lập kết quả riêng dù cùng hàng nguồn trong Playground. |
| WebKit 16.5 | [`releases/Apple/Safari-16.5-iOS-16.5`](https://github.com/WebKit/WebKit/tree/8db330e78c6665074e89979548d0ccf8a3f1cb24) → `8db330e78c6665074e89979548d0ccf8a3f1cb24`. Phiên bản trong `Configurations/Version.xcconfig` là `615.2.9.10.3`. |
| WebKit 17.0 | [`releases/Apple/Safari-17-iOS-17.0`](https://github.com/WebKit/WebKit/tree/ebecfd8330eb8a467e4a0e037d4d5cc7a3a9a8ef) → `ebecfd8330eb8a467e4a0e037d4d5cc7a3a9a8ef`. Phiên bản nguồn `616.1.27.10.13`. Tên tag dùng `Safari-17`. |
| Playground | [`b447a3a64d7a08167bbc858d7ede7c7568c4ae02`](https://github.com/Lessica/WebKitPlayground/tree/b447a3a64d7a08167bbc858d7ede7c7568c4ae02) dùng patch có tên `webkit_iOS_16.4.1-worktree-20260411-143740.patch` cho cả 16.5 và 16.5.1. Đã tính SHA-256 cho patch và hai tệp phụ trợ. |
| Kiểm tra patch | Đã tải đúng 17 tệp có trong phần diff tại mỗi commit vào thư mục tạm, chạy `git apply --check --verbose` và không sửa nguồn. Bản 16.5 qua 17/17 tệp. Bản 17.0 báo xung đột tại 4 tệp ở mục 5. Kết quả chỉ xác nhận ngữ cảnh văn bản. |
| CI và thiết bị | [Xác minh nguồn](https://github.com/viking7474/webkit/actions/runs/51733227015) và [kiểm thử trang WKProbe trên Chrome/Linux](https://github.com/viking7474/webkit/actions/runs/51745539055) đã đạt. G0–G5 cần thêm bằng chứng trên thiết bị. |
| SDK iOS | [Smoke trên macOS 26 Intel](https://github.com/viking7474/webkit/actions/runs/51746117531) đạt với Xcode 26.6 (17F113), SDK 26.5 (23F81a). Đọc được `LC_BUILD_VERSION` của tệp thực thi với platform IOS, arm64 và minOS 16.5. Runner còn 135.313 MiB trước khi thử. Phép thử chỉ link WebKit hệ thống. |

Phiên bản nguồn không xác định chuỗi UA hay binary trên máy. [Tệp khóa](ci/sources.lock.json) lưu riêng mã đối tượng tag và commit sau khi giải tham chiếu. Chỉ dùng commit làm đầu vào build. Bất kỳ thay đổi tag, phiên bản hoặc hash nào cũng phải được xem xét trước khi cập nhật khóa.

## 2. Chọn runner và quản lý chi phí

[Image Intel](https://github.com/actions/runner-images/blob/main/images/macos/macos-15-Readme.md) và [image ARM](https://github.com/actions/runner-images/blob/main/images/macos/macos-15-arm64-Readme.md) đều liệt kê `/Applications/Xcode_16.4.app`. [Apple công bố](https://developer.apple.com/xcode/system-requirements) Xcode này có SDK 18.5 và hỗ trợ deployment target iOS 15–18. SDK dùng để biên dịch và phiên bản iOS tối thiểu là hai thuộc tính khác nhau. Mã cũ vẫn có thể gặp lỗi compiler, header, SPI, API và ABI.

| Nhãn GitHub | CPU và RAM công bố | Số tác vụ Xcode | Khi chọn |
| --- | --- | --- | --- |
| `ubuntu-24.04` | Linux x64 | — | Tự chạy bước xác minh cho mọi chế độ. Chọn `sources` để dừng ở đây. |
| `macos-15-intel` | 4 CPU Intel, 14 GB | 4 | RAM gấp đôi máy ARM tiêu chuẩn. Xcode biên dịch chéo cho iPhone `arm64`. |
| `macos-15` | 3 lõi M1, 7 GB | 2 | Thử nếu tool phụ thuộc kiến trúc máy build hoặc muốn kiểm chứng trên ARM. Theo dõi áp lực RAM. |
| `macos-26` | ARM tiêu chuẩn, 7 GB | 2 | [Image riêng](https://github.com/actions/runner-images/blob/main/images/macos/macos-26-arm64-Readme.md) dùng Xcode 26.6 và SDK 26.5. Dùng để thử khả năng tương thích khi macOS 15 phải xếp hàng lâu. |
| `macos-26-intel` | 4 CPU Intel, 14 GB | 4 | Mặc định. [Bản Intel](https://github.com/actions/runner-images/blob/main/images/macos/macos-26-Readme.md) với cùng Xcode 26.6 và SDK 26.5. Có thể dùng khi hàng đợi ARM thiếu máy. |
| `macos-15-large` | 12 CPU Intel, 30 GB | 8 | Tùy chọn tính phí cho tổ chức đủ điều kiện. Chỉ cân nhắc nếu thiếu CPU, RAM hoặc vượt thời gian. |

[Máy tiêu chuẩn](https://docs.github.com/en/actions/reference/runners/github-hosted-runners) và [máy lớn](https://docs.github.com/en/actions/reference/runners/larger-runners) ở trên đều ghi SSD 14 GB. Đo dung lượng thực tại mỗi job. Chuyển sang `large` không đảm bảo tăng dung lượng. [Giới hạn GitHub](https://docs.github.com/en/actions/reference/limits) là 6 giờ mỗi job. Workflow dành 12 phút cho verify, 15 phút cho smoke hoặc tối đa 355 phút cho một job build. Bộ theo dõi dừng biên dịch ở phút 315 tính từ lúc bắt đầu script hoặc khi còn dưới 1.536 MiB, để dành thời gian và đĩa ghi báo cáo.

**Chi phí** phụ thuộc loại repo và hạn mức tài khoản. Runner tiêu chuẩn cho repo công khai được GitHub miễn phí theo điều kiện sử dụng. Không cần công khai mã để chạy. Với repo riêng, sau khi dùng hết hạn mức, [đơn giá tham khảo](https://docs.github.com/en/billing/reference/actions-runner-pricing) là 0,062 USD/phút cho macOS tiêu chuẩn. Ví dụ 180 phút tương ứng 11,16 USD. [Máy lớn](https://docs.github.com/en/actions/concepts/runners/larger-runners) cần tổ chức GitHub Team hoặc Enterprise Cloud và có thể tính phí cả repo công khai. Đơn giá tham khảo của Intel Large là 0,077 USD/phút, tương ứng 13,86 USD cho 180 phút. Đây là ví dụ cho riêng phần macOS, chưa tính Linux, lưu trữ hoặc thuê bao. Kiểm tra ngân sách trong Billing trước khi chạy dài. Không có lịch tự động và không tự chuyển sang máy trả phí.

## 3. Cách chạy từ Windows hoặc GitHub

1. Workflow đã có trên `main`. Mỗi lần chạy đều kiểm tra [các tình huống đóng gói](ci/test_hosted_build.py) trên Ubuntu bằng dữ liệu mô phỏng trước khi truy cập nguồn. Có thể chạy `py -3 -B docs/ci/test_hosted_build.py -v` trên Windows. Kiểm tra `sources` có hàng đợi riêng để không chiếm chỗ của job macOS.
2. Mở **Actions → WebKit iOS • GitHub-hosted → Run workflow**. [GitHub yêu cầu workflow có trên nhánh mặc định](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow). Chọn `mode` theo bảng bên dưới và giữ `macos-26-intel` cho lần đầu. Tùy chọn `binaries` bật mặc định để tải sản phẩm về. Có thể bỏ chọn nếu chỉ cần báo cáo.
3. Chờ mỗi lần chạy kết thúc, mở **Summary → Artifacts** và kiểm tra mục 6. Cùng một nhóm concurrency chỉ chạy một lượt tại một thời điểm. Mỗi image có hàng đợi thử SDK riêng. Các lượt build engine dùng chung một hàng đợi. Chờ lượt trước kết thúc để tránh thay thế một yêu cầu đang chờ.
4. Nếu đã đăng nhập GitHub CLI và repository dùng nhánh `main`, lệnh tương đương cho lượt hạ đích là `gh workflow run webkit-build.yml --ref main -f mode=probe17 -f macos=macos-26-intel -f binaries=true`. Chỉ cần dùng giao diện web hoặc CLI.

| Thứ tự | `mode` | Nguồn và đích | Điều cần xác nhận |
| --- | --- | --- | --- |
| 1 | `sources` | Hai commit, chỉ Ubuntu | `verified.json` phải có 17 tệp qua kiểm tra patch. `schemes.json` phải có nhóm JSC và nhóm engine cho cả hai revision. |
| 1b | `source-audit` | Hai cây mã trên Ubuntu | [Kiểm tra checkout](ci/audit_checkout.py) lấy tuần tự hai cây mã, xác nhận từng ID target trong project Xcode, kiểm tra patch và so sánh `Source/`. Kết quả nằm trong `audit.json`. |
| 2 | `hosted-smoke` | SDK hệ thống → iOS 16.5 | Compile/link đoạn Objective-C gọi WKWebView, kiểm tra binary arm64. Chưa biên dịch engine. |
| 3 | `jsc17` | JSC 17 → iOS 16.5 | Thử bmalloc, WTF và JavaScriptCore. Đo thời gian, đĩa, lỗi compiler trước khi build toàn bộ. |
| 4 · C | `upstream17` | WebKit 17 → iOS 17.0 | Thử revision 17 với toolchain hiện có, tách lỗi SDK mới khỏi lỗi hạ đích. |
| 5 · D | `probe17` | WebKit 17 → iOS 16.5 | Giữ cùng SHA, Xcode, runner, flags như C. Đổi duy nhất deployment target. Đây là lượt build chính cho yêu cầu port. |
| A | `upstream16` | WebKit 16.5 → iOS 16.5 | Đối chứng với cùng SDK mới. Chạy trước khi đánh giá bản B hoặc khi cần phân loại lỗi chung giữa 16 và 17. |

**Khi chờ máy macOS lâu**, có thể chạy trực tiếp `jsc17`. Mỗi lượt build engine tự thực hiện ca `hosted-smoke` trên chính máy vừa được cấp. Nếu thử biên dịch, liên kết hoặc kiểm tra binary thất bại, job ghi `phase=sdk-smoke` rồi dừng trước bước tải mã WebKit. Chỉ khi `sdk_smoke=SYSTEM_SDK_LINKED` mới chuyển sang checkout.

**B và E là đợt phát triển sau.** B sẽ dùng patch Playground đã duyệt trên nền A. E sẽ dùng các patch tương thích iOS 16 đã duyệt trên nền D. Workflow hiện build mã gốc với scheme rút gọn. Không tự mang patch 16 sang 17, không hạ phiên bản Xcode ngoài image được hỗ trợ.

## 4. Cách build engine trên máy GitHub

[Script điều phối](ci/hosted_build.py) tạo cây mã riêng dưới `RUNNER_TEMP/wk-ci`. Mỗi lần thử là một build sạch. Không cần ký để compile và link framework. Chưa có bước phát hành, cài đặt hay thay đổi hệ thống iPhone.

1. [Kiểm tra nguồn](ci/verify_sources.py) đối chiếu tag object, commit, số phiên bản, hash patch và hai tệp phụ trợ. Job Ubuntu còn đọc XML thật tại mỗi revision và thử sinh hai danh sách target trước khi cấp thời gian macOS.
2. Trên macOS, script xác minh `RUNNER_ENVIRONMENT=github-hosted` và cặp Xcode/SDK đã ghim cho image. Giữ nguyên image giữa các lần chạy C và D để tách lỗi do đổi deployment target. [Git fetch](https://git-scm.com/docs/git-fetch) lấy một tag ở độ sâu 1 với `--filter=blob:none`. [Sparse checkout](https://git-scm.com/docs/git-sparse-checkout) lấy Source, Tools, WebKitLibraries, Configurations, workspace, metadata, resources và tệp gốc. Các bộ LayoutTests, JSTests và website được bỏ khỏi cây làm việc. So lại SHA trước khi build.
3. Từ [scheme gốc của WebKit 17](https://github.com/WebKit/WebKit/blob/ebecfd8330eb8a467e4a0e037d4d5cc7a3a9a8ef/WebKit.xcworkspace/xcshareddata/xcschemes/Everything%20up%20to%20WebKit%20%2B%20Tools.xcscheme), tạo `HostedWebKit.xcscheme` tạm cho đúng revision. Giữ bmalloc, WTF, JavaScriptCore, WebGPU, ANGLE, WebCore và target WebKit `Framework, XPC Services, and daemons`. Xcode vẫn được phép giải quyết các dependency ngầm. Không yêu cầu trực tiếp MiniBrowser, WebKitLegacy, gtest hay bộ công cụ test. [build-webkit của revision 17](https://github.com/WebKit/WebKit/blob/ebecfd8330eb8a467e4a0e037d4d5cc7a3a9a8ef/Tools/Scripts/build-webkit#L358-L363) chọn WebKitLegacy nếu truyền `--only-webkit`.
4. Chạy `xcodebuild` với workspace gốc, Release, `iphoneos`, `generic/platform=iOS`, chỉ `arm64`. Tắt ký, index store, LTO và thông tin debug cho bản thăm dò. Đọc `args.json` để tái hiện lệnh. Theo dõi đĩa trong lúc biên dịch. Các lượt JSC và engine độc lập, không tái sử dụng file object hay DerivedData từ job trước.
5. Chỉ lấy kết quả tại `products/Release-iphoneos` của lượt hiện tại. Kiểm tra platform iOS, kiến trúc, minOS, UUID, SHA-256, dependency và danh sách XPC. Nếu chọn `binaries`, đóng gói tar.gz giữ quyền thực thi và symlink, kèm SHA-256. Khi cần dSYM, tạo cấu hình chẩn đoán riêng và đo lại tài nguyên.

### Nếu gặp giới hạn runner

| Dấu hiệu | Xử lý trong GitHub Actions |
| --- | --- |
| GitHub báo không cấp được runner | Xem phần Annotations của job. Nếu runner ID là 0 và danh sách bước trống, ghi `NOT_RUN` cho compiler và thiết bị. Chỉ chạy lại khi có máy. Đổi image thì ghi lại Xcode, SDK và kiến trúc host. |
| `DISK_BUDGET`, `No space left on device` | Đọc `resources.csv` và `after_checkout_mib`. Tắt upload binary nếu lỗi lúc đóng gói. Nếu hết đĩa trong compile, đo kích thước Source, products và intermediates ở lần chẩn đoán tiếp theo. Thử image còn lại để so sánh. Chỉ tách tiếp theo module nếu xác định được đủ header sinh tự động, thư viện và điều kiện link cần chuyển. |
| `TIME_BUDGET` hoặc GitHub hủy job | Xem bước nào tốn thời gian. Nếu CPU là giới hạn, chạy lại cùng preset trên máy Large khi có ngân sách. Không đặt timeout vượt giới hạn GitHub. Chưa có cơ chế resume giữa hai VM. |
| Hết RAM | Giảm `JOBS` trong script và chạy lại cùng SHA, hoặc tăng RAM bằng máy GitHub phù hợp. |
| Thiếu header hoặc công cụ | Kiểm tra đường dẫn có bị loại bởi sparse checkout hoặc scheme rút gọn trước. Nếu chỉ có trong SDK nội bộ, ghi phụ thuộc và tìm API công khai hoặc fallback đáp ứng cùng hành vi. |
| C và D cùng lỗi | Ưu tiên lỗi chung do toolchain, project hoặc mã nguồn công khai. Nếu chỉ D lỗi, bắt đầu với availability và symbol phụ thuộc minOS. |
| Thiếu framework hoặc XPC | Đối chiếu `SYMROOT`, `BUILT_PRODUCTS_DIR`, platform filters và dependency của scheme gốc. Không lấy framework hệ thống để điền vào gói. |

Nếu mọi cấu hình hosted khả dụng đều hết tài nguyên, ghi lại số đo và trạng thái bị chặn cho full build. Việc chia pipeline nhiều job cần kiểm chứng giao diện giữa các module. Kết quả JSC riêng chưa thay thế được lượt build engine.

### Quy trình P1 cho bản đối chứng B

1. Tạo thư mục build mới. Đặt mã WebKit tại `run/WebKit` và hai tệp `JavaScriptCoreABIShim.cpp`, `WebKitAdditionsABIShimIOS.mm` trong `run/scripts/abi-shims/src/`. Patch dùng đường dẫn tương đối `../../../scripts/abi-shims/src/` từ bên trong hai thư mục nguồn. Kiểm tra đường dẫn sau khi sinh danh sách source của Xcode.
2. Tải đúng commit Playground, kiểm tra SHA-256 của ba tệp bằng khóa. Chạy lại `git apply --check` trên toàn cây 16.5 sạch, ghi danh sách tệp thay đổi. Kiểm tra riêng các phần liên quan JIT, ABI, touch/IPC và UA trước khi sử dụng. Nếu một phần làm giảm bảo vệ, dừng hướng đó và lưu nguyên nhân. Không dùng tùy chọn ép áp patch.
3. Build bằng cấu hình A để đo riêng ảnh hưởng của patch. Đây là đối chứng thu hẹp một kiến trúc. README của Playground còn dùng cả `arm64e`, ccache và điều chỉnh cảnh báo. Ghi rõ khác biệt. Nếu cần đo ảnh hưởng của chúng, tách từng lượt. Giữ A và B độc lập.
4. Lưu kết quả từng tiến trình. Chỉ xét G1 khi xác nhận được nguồn gốc bộ framework thực sự nạp và có đường khôi phục. Các script đóng gói, đẩy tệp sang thiết bị hay thay đổi trình nạp nằm ngoài workflow.

## 5. P2 · Xử lý chênh lệch 16.5 → 17.0

[Lượt kiểm kê đầu tiên trên GitHub](https://github.com/viking7474/webkit/actions/runs/51744181148) chạy trên Linux trong 1 phút 47 giây. Checkout 16.5 mất 47,51 giây, chiếm 932,2 MiB. Checkout 17.0 mất 50,21 giây, chiếm 1.120,3 MiB. Kích thước đo bằng `du -sk` gồm cả `.git`, chưa có tệp sinh ra bởi Xcode. ID của các target trong hai scheme rút gọn đều có trong các project của hai revision.

| Phạm vi | Thêm | Thay đổi | Xóa |
| --- | ---: | ---: | ---: |
| JavaScriptCore | 52 | 1.008 | 32 |
| WebCore | 639 | 4.848 | 397 |
| WebKit | 196 | 2.140 | 73 |
| Toàn bộ `Source/`, gồm thư viện phụ thuộc | 7.130 | 13.076 | 1.634 |

Cách đếm dùng đường dẫn và metadata Git ở hai commit. Đổi tên được tính như một lần xóa và một lần thêm. Những con số này mô tả phạm vi thay đổi mã nguồn. Số lỗi cần sửa phụ thuộc vào kết quả biên dịch và kiểm thử.

**Không áp toàn bộ patch 16.5 sang 17.0.** Khi thử kiểm tra cùng patch trên revision 17, Git báo bốn tệp sau. Số dòng là vị trí hunk mà Git báo, không phải kết luận lỗi biên dịch. Các phần còn lại vẫn cần review hành vi.

| ID và tệp trong `Source/` | Hướng xử lý | Ca xác minh trước khi đóng |
| --- | --- | --- |
| P2-01 · `JavaScriptCore/runtime/JSDateMath.cpp`, dòng 98 | So sánh khai báo ICU và symbol mà mã 17 dùng với SDK 17 và runtime 16.5. Giữ logic upstream nếu đã đủ. Tránh khai báo trùng và phụ thuộc bắt buộc vào symbol vắng mặt. | Kiểm tra Date/Intl trong UTC, Asia/Ho_Chi_Minh và vùng có giờ mùa hè, gồm giờ thiếu hoặc lặp. |
| P2-02 · `WebCore/bindings/js/JSDOMGlobalObject.cpp`, dòng 62 | Đối chiếu chữ ký getter/setter, header và symbols giữa JSC và WebCore cùng build. Không mang tên symbol C++ của revision 16 sang revision 17 theo suy đoán. | Getter/setter DOM đúng trong cùng origin, iframe khác origin vẫn bị hạn chế đúng quy tắc. |
| P2-03 · `WebCore/loader/FrameLoader.cpp`, dòng 2869 | Thay đổi của Playground ở đây thêm dấu UA. Loại khỏi loạt patch engine 17. Dùng [điểm tạo UA gốc](https://github.com/WebKit/WebKit/blob/ebecfd8330eb8a467e4a0e037d4d5cc7a3a9a8ef/Source/WebCore/platform/ios/UserAgentIOS.mm#L88) và WebPageProxyIOS khi kiểm tra P4. | So sánh UA native, request và JS theo host, mode và redirect. Không chèn marker vào bản cần đo. |
| P2-04 · `WebKit/WebProcess/WebPage/EventDispatcher.h`, dòng 26 | Rà điều kiện biên dịch touch, header, WebTouchEvent, EventDispatcher và WebPage ở hai đầu. Sinh lại IPC từ `.messages.in` bằng cùng toolchain. | Tap, kéo, cuộn, zoom đa điểm, hủy chạm, đổi nền và tái tạo WebContent. Không có thông điệp lạ hoặc treo. |

Những mục dưới đây là **giả thuyết cần kiểm tra** từ [PlatformHave.h](https://github.com/WebKit/WebKit/blob/ebecfd8330eb8a467e4a0e037d4d5cc7a3a9a8ef/Source/WTF/wtf/PlatformHave.h#L1341-L1385) và [PlatformEnableCocoa.h](https://github.com/WebKit/WebKit/blob/ebecfd8330eb8a467e4a0e037d4d5cc7a3a9a8ef/Source/WTF/wtf/PlatformEnableCocoa.h#L854-L907). Chỉ đặt trạng thái lỗi sau khi có log hoặc kiểm thử tái hiện.

| ID | Điểm cần kiểm | Điều kiện đóng hoặc dừng |
| --- | --- | --- |
| P2-05 · SDK và liên kết | So sánh macro `MIN_REQUIRED` với `MAX_ALLOWED` ở C/D. Kiểm tra dependency bắt buộc, API có trên SDK 17 nhưng thiếu khi chạy 16.5 và symbol được gọi lúc khởi động. | API tùy chọn đi theo nhánh hỗ trợ của upstream và có kiểm thử khi vắng mặt. Thiếu phụ thuộc bắt buộc thì chặn G2. |
| P2-06 · Networking và storage | `HAVE_NW_PROXY_CONFIG`, `HAVE_CFNETWORK_SEPARATE_CREDENTIAL_STORAGE`, cookie và cache giữa kho tạm, kho bền và origin. | HTTPS hợp lệ chạy, chứng chỉ sai bị từ chối, danh tính thử không rò. Dừng nếu phải hạ TLS hoặc trộn kho. |
| P2-07 · Rendering, GPU và vòng đời | `HAVE_SETUSEIOSURFACEFORTILES`, `ENABLE_WEBGL_IN_WORKERS`, điều kiện media và tiến trình GPU. | Cuộn, nền/tiền cảnh, canvas và media hoạt động theo phạm vi đã chốt. Ghi riêng tính năng phụ bị thiếu. Không ép bật macro toàn cục. |
| P2-08 · Thành phần và ABI | Kiểm kê JSC, WebCore, WebKit, WebContent, Networking, GPU nếu sử dụng và các binary phụ thuộc. Kiểm tra `otool -L`, `nm`, `vtool`, kiến trúc, UUID, dSYM và nguồn sinh IPC. | Không có symbol bắt buộc bị thiếu, không dùng kết quả build cũ, không trộn helper khác revision. Thiếu bằng chứng thì chưa đạt. |

Mỗi thay đổi cần một mục trong `reports/compatibility.csv` dự kiến, gồm ID, commit, tệp/dòng, cấu hình, lỗi tái hiện, bắt buộc hay tùy chọn, hướng sửa, test đúng và test lỗi, người xác nhận, liên kết job. Dùng `patches/16-control/`, `patches/17-ios16/` và `integration/xnew/` riêng. Mỗi loạt có thứ tự và SHA-256 cho từng patch. Các thư mục này chỉ cần tạo khi có nội dung.


## 6. Đọc kết quả và lấy sản phẩm

| Artifact | Nội dung | Hạn lưu đề xuất trong workflow |
| --- | --- | --- |
| `sources-<run>-<attempt>` | Hai SHA nguồn, kiểm tra patch và danh sách target trong `verified.json`, `schemes.json`. Hai trường build và device trong báo cáo này chỉ mô tả bước xác minh. | 7 ngày |
| `report-<mode>-<run>-<attempt>` | `manifest.json`, phiên bản công cụ, thời gian và tài nguyên. Với engine, xem thêm `args.json`, `resources.csv`, `first-errors.txt`, `build-tail.txt`, `images.json` và `helpers.json` tùy bước đạt được. Smoke có `smoke.json`. | 7 ngày |
| `unsigned-<mode>-<run>-<attempt>` | `ios-arm64-unsigned.tar.gz` và `SHA256SUMS`. Chỉ có khi build thành công, qua kiểm tra sản phẩm và bật `binaries`. Bản JSC chỉ chứa JavaScriptCore. | 1 ngày |

Trên Windows, tải artifact qua GitHub, giải nén lớp ZIP và chạy `Get-FileHash -Algorithm SHA256 .\ios-arm64-unsigned.tar.gz` trong PowerShell. Đối chiếu với `SHA256SUMS` và `archive_sha256` trong manifest. Giữ nguyên tar.gz để bảo toàn symlink nếu cần dùng sau. Chưa có gói IPA hay ký ứng dụng.

- `SYSTEM_SDK_LINKED` xác nhận trình biên dịch và SDK hệ thống hoạt động cho đoạn thử.
- `JSC_BUILT` xác nhận đã kiểm tra binary JavaScriptCore.
- `FRAMEWORKS_AND_XPC_BUILT` yêu cầu có JavaScriptCore, WebCore, WebKit và ít nhất WebContent, Networking. Kiểm tra riêng GPU theo cấu hình. Trạng thái này chưa xác nhận ABI lúc chạy hoặc nguồn gốc tiến trình trên iPhone.
- `FAILED` ghi bước và thông báo nếu script đã kịp tạo manifest. Nếu runner bị hủy cứng, đọc log trên GitHub. Artifact có thể thiếu. Lỗi tải artifact cần xem ở bước upload.

Đã chạy kiểm tra tag và patch, phân tích scheme thật của cả hai commit, kiểm tra workflow bằng actionlint 1.7.12 và thử quy trình sparse checkout trên Git tạm. Các ca thử đóng gói, kiểm tra minOS và phát hiện thiếu XPC dùng tệp mô phỏng trên Windows. Đọc `resources.csv` và `manifest.json` của từng lần build để đánh giá dung lượng thực tế.

**Điểm dừng quan trọng.** WebKit [ghi rõ giới hạn cài đặt bản device build](https://webkit.org/building-webkit/). Việc ứng dụng thử link thành công với SDK hay tạo được WKWebView chưa chứng minh đã chọn engine mới. Trong [kiến trúc đa tiến trình](https://docs.webkit.org/Deep%20Dive/Architecture/WebKit2.html), phải xác minh cả host, WebContent, Networking và GPU khi dùng. Nếu môi trường hiện có không cung cấp cách thử trong phạm vi ứng dụng, bảo toàn cơ chế bảo vệ và xác minh từng tiến trình, ghi `G1 BLOCKED`. Vẫn có thể hoàn thành P2 và thử simulator riêng, không thay đổi dyld, shared cache hoặc Safari hệ thống trong CI.

## 7. Nghiệm thu trên thiết bị và quyết định tiếp tục

**Ứng dụng thử.** Tạo app `WKProbe` với bundle ID riêng, nội dung HTML/JS cục bộ có hash, không polyfill, không hook xnew, không đăng nhập thật. Mặc định dùng `WKWebsiteDataStore.nonPersistent()`. Các bài kiểm tra lưu bền dùng app thử với dữ liệu tổng hợp, tách hẳn khỏi hồ sơ người dùng. Có nút tải lại, ghi mã ca và ghi nhận `webViewWebContentProcessDidTerminate`. Không tự tải lại vô hạn để che crash.

**Kiểm soát biến SDK của app.** Bản chính dự kiến link SDK 18.5, deployment target 16.5. Chạy cùng binary app thử trên iOS 16.5 gốc, bản đối chứng B, bản E và iOS 17 tham chiếu nếu môi trường cho phép. Ghi Xcode, SDK và minOS. Ca đối chiếu với app link SDK 16.4 chỉ dùng nếu đã có binary phù hợp, nếu thiếu thì ghi SKIP. [RuntimeApplicationChecksCocoa.cpp](https://github.com/WebKit/WebKit/blob/ebecfd8330eb8a467e4a0e037d4d5cc7a3a9a8ef/Source/WTF/wtf/cocoa/RuntimeApplicationChecksCocoa.cpp#L195-L199) và [WebPreferencesDefaultValues.cpp](https://github.com/WebKit/WebKit/blob/ebecfd8330eb8a467e4a0e037d4d5cc7a3a9a8ef/Source/WebKit/Shared/WebPreferencesDefaultValues.cpp#L289-L296) cho thấy app link SDK cũ có thể tắt popover mặc định. Không dùng thất bại của riêng app SDK cũ để kết luận đã nạp sai WebCore.

| Cổng | Phép thử và bằng chứng | Khi chưa đạt |
| --- | --- | --- |
| G0 · Khóa đích | Xác nhận model, build OS, kiến trúc, tình trạng máy thử, kho thử và thiết bị iOS 17 tham chiếu. Dùng dữ liệu giả để diễn tập khôi phục. Lưu ID cấu hình. | Chỉ thực hiện phân tích, build và chuẩn bị ca thử. |
| G1 · Bản 16 | So UUID theo slice của các image thực nạp với manifest B từ chẩn đoán được phép. So app ngoài phạm vi trước và sau khôi phục. | `LOAD-BASELINE` nếu vẫn chạy bản gốc, `LOAD-MIXED` nếu lẫn phiên bản, `LOAD-UNKNOWN` nếu thiếu bằng chứng. Cả ba đều chặn bước chạy engine 17. |
| G2 · Bản 17 | E build và link sạch cùng revision cho mọi thành phần bắt buộc. Đóng tất cả lỗi chặn của P2. | Sửa theo lỗi đầu tiên, chạy lại ca hồi quy. Nếu API bắt buộc không thể thay thế an toàn, chuyển sang đánh giá backport hẹp. |
| G3 · Engine | Sau G1 và G2, đối chiếu lại toàn bộ UUID với E. Chạy hai ca chức năng bên dưới, 10 lần mở nguội và 3 lần tạo lại WebContent bằng công cụ thử được phép. | Ghi lỗi theo lần, chặn nghiệm thu nếu crash, treo, trộn revision hoặc không thể xác nhận nguồn. |
| G4 · Web và UA | HTTPS, chứng chỉ sai, GET/POST, redirect từng hop, iframe cùng/khác origin, resource, fetch/XHR, worker, cookie, IndexedDB, lưu riêng tư, tương tác và media. Đối chiếu UA native, JS và mạng cho từng mode. | Ghi riêng `UA` và `WEB-FLOW`. Chọn một tác vụ web cụ thể có tiêu chí hoàn thành trước khi ký kết quả. |
| G5 · MobileSafari | Chỉ sau G4 và quyết định mở phạm vi mới. Chạy lại G3, G4 cho tab thường và riêng tư, khôi phục và kiểm tra app ngoài phạm vi. | Giữ kết quả ở ứng dụng thử. Không quy đổi kết quả WKWebView sang MobileSafari. |

[Trang thử WKProbe](../tests/wkprobe/engine.html) là tệp HTML độc lập để đóng gói làm tài nguyên trong ứng dụng thử. Dùng chính tệp đó trên các máy tham chiếu, không chèn thêm JavaScript. Biên bản JSON ghi kết quả Set và thứ tự thao tác popover, luôn để `engine=UNVERIFIED`. So SHA-256 tệp với `fixture.json` của lượt kiểm tra trên GitHub.

[Ca kiểm tra giao diện](../tests/wkprobe/test_page.py) chạy bằng ChromeDriver trên Ubuntu ở hai chế độ `sources` và `source-audit`. Nó bấm mở, chạm bên ngoài, mở lại, đóng bằng nút, khởi động lại bài thử rồi cố ý đóng sai thứ tự để kiểm tra báo lỗi. Kết quả chỉ đánh giá chính trang thử. Hai ca phân biệt engine phải được chạy trước trên hai hệ điều hành tham chiếu.

1. **JavaScriptCore.** Kiểm tra `typeof Set.prototype.intersection`, sau đó tính `new Set([1,2,3]).intersection(new Set([2,3,4]))` và xác nhận tập kết quả chỉ có 2 và 3. Thử thêm tập rỗng. [SetPrototype.cpp](https://github.com/WebKit/WebKit/blob/ebecfd8330eb8a467e4a0e037d4d5cc7a3a9a8ef/Source/JavaScriptCore/runtime/SetPrototype.cpp#L93-L99) kiểm tra `useSetMethods`. [OptionsList.h](https://github.com/WebKit/WebKit/blob/ebecfd8330eb8a467e4a0e037d4d5cc7a3a9a8ef/Source/JavaScriptCore/runtime/OptionsList.h#L571) đặt mặc định bật tại revision 17.
2. **WebCore.** Nút HTML có `popovertarget` điều khiển phần tử `popover="auto"`. Chạm mở, chạm ngoài để đóng, mở lại rồi đóng bằng nút. Quan sát `:popover-open` và sự kiện toggle. Nếu hai bản tham chiếu cho kết quả giống nhau, thay ca phân biệt trước khi kết luận G3.

Ghi mỗi dòng kết quả theo `run_id, app_build, linked_sdk, os_build, fixture_sha, component_uuid, mode, case_id, expected, observed, result, evidence`. Dùng `PASS`, `FAIL`, `SKIP` hoặc `NOT_RUN` và ghi lý do. Tách bốn kết luận `ENGINE`, `UA`, `WEB-FLOW` và `SAFARI`. Mười lần mở nguội là ngưỡng thử ban đầu, chưa đủ đánh giá phát hành.

**Khôi phục** ngay khi ảnh hưởng ngoài ứng dụng thử, chạm dữ liệu thật, cần nới bảo vệ, xảy ra trộn IPC hoặc không thể xác minh hoàn nguyên. Dừng phiên thử, khôi phục cấu hình đối chứng, mở lại ứng dụng gốc, so UUID và dữ liệu mẫu. Giữ kho thử riêng, không mở kho của bản port bằng bản cũ.

## 8. Thứ tự bàn giao và ước lượng

| Đợt | Sản phẩm phải có | Dự toán kỹ thuật, chưa tính chờ máy |
| --- | --- | --- |
| P0–P1 | Báo cáo nguồn và smoke, thử JSC, số đo máy GitHub, hồ sơ thiết bị, kết quả A/B và biên bản G1 | Chốt lại sau các lần build đầu. Mốc 2–5 ngày của kế hoạch gốc giả định đúng cặp toolchain cũ, điều này chưa đạt trên GitHub. |
| P2 chạy song song phần phân tích | Kết quả C/D, sổ chênh lệch, xử lý bốn xung đột theo nhu cầu, thử nghiệm lỗi chặn lớn nhất, xác định phạm vi E | 3–5 ngày công cho kiểm kê đầu tiên. Ước lượng lại sau khi có log. |
| P3–P4 | Bản E có manifest, WKProbe, kết quả bốn cấu hình, hồi quy và diễn tập hoàn nguyên | Theo dự toán gốc, toàn P0–P4 khoảng 25–47 ngày công trong kịch bản thuận lợi. Không cộng lặp hai dòng trên. |
| P5–P6 | Quyết định giữ app thử, mở thử Safari, backport hẹp hoặc dừng. Bàn giao patch, bằng chứng, các lỗi còn mở và kế hoạch bảo trì. | P5 riêng 5–15+ ngày công nếu G4 đạt và cần Safari. |

**Mốc quyết định sau lần chạy đầu.** Nếu `sources` lỗi, sửa đầu vào trước khi chạy job macOS. Nếu smoke lỗi, kiểm tra image và SDK. Nếu A/C lỗi, phân loại toolchain, SDK hay nguồn công khai. Nếu C đạt còn D lỗi, ưu tiên chênh lệch do minOS. Nếu build đạt nhưng G1 bị chặn, báo cáo kết quả build cùng giới hạn kiểm chứng và giữ nguyên thiết bị.
