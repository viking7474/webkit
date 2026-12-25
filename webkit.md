# Kế hoạch R&D: Port WebKit của Safari 17 lên iOS 16

> Trạng thái: kế hoạch kỹ thuật, chưa build, chưa chạy trên iOS, chưa thay đổi xnew hoặc thiết bị ngoài tài liệu này.
>
> Kế hoạch được lập với Astra 6.3 Ultra.

## Quyết định

Port **engine thật**, bắt đầu bằng một app kiểm thử WKWebView trên một build iOS 16, sau đó mới xét MobileSafari. Dùng WebKitPlayground làm nền cho đường build và mốc tương thích iOS 16; chỉ mượn từ Web Port nguyên tắc thu hẹp phạm vi, tách dữ liệu và có đường lùi. Không mang nguyên cơ chế WebKitLegacy của iOS 6 sang iOS 16.

WebKitPlayground nguyên trạng là đối chứng, không phải sản phẩm: bảng của repo liệt kê các cặp Safari 16.x / iOS 16.x, còn WKDebugUA/1.0 chỉ là dấu nhận biết. Web Port công bố engine WebKit 2026 chạy trong MobileSafari/WebSheet trên iOS 6.1 armv7; kết quả đó không xác nhận WKWebView đa tiến trình trên iOS 16. Không bắt buộc đo UA trước khi bắt tay port; kiểm tra UA là hạng mục nghiệm thu riêng.

### Phạm vi và ràng buộc

- Đích ban đầu: một thiết bị thử riêng, một build iOS 16.x, một kiến trúc đích, một phiên bản môi trường build và một revision WebKit dòng Safari 17.0. Nếu chưa có máy đích, lấy 16.5.1 làm **ứng viên** vì có hàng tương thích trong Playground; không gán nó cho máy của anh khi chưa xác nhận.
- Sản phẩm tách hai trạng thái: **WKWebView thử nghiệm đạt** và **MobileSafari đạt**. Không gọi hai trạng thái này tương đương, cũng không gọi engine port là Safari 17 nguyên bản.
- Không triển khai toàn hệ thống, không làm yếu sandbox, TLS hoặc cơ chế bảo mật để đạt mốc. Không thử với hồ sơ chính, phiên đăng nhập thật hoặc dữ liệu thật; không thay đổi Clear, Keychain, Backup hay profile xnew ở giai đoạn R&D.
- Tách upstream patch, lớp tương thích iOS 16 và phần tích hợp xnew. Không đổi cùng lúc nhiều biến; giữ bản build đối chứng không sửa. Giữ cơ chế interop mặc định an toàn khi API/tính năng không khả dụng.

## Mốc nguồn và các điều đã biết

| Nhánh | Vai trò | Chứng cứ / quyết định còn mở |
| --- | --- | --- |
| Safari gốc trên đúng iOS 16 đích | Đối chứng hành vi, độ ổn định và khôi phục | Chưa có model, build OS và bản ghi trên máy đích |
| WebKitPlayground + tag dòng 16.x tương ứng | Đối chứng quy trình build và hợp đồng chạy trên máy đích | README có Xcode/SDK theo từng hàng; phải khóa commit patch và hash sản phẩm |
| WebKit Safari 17.0 | Nguồn engine cần port | Chưa chốt tag/commit chính xác; lấy từ upstream, đối chiếu với bản tham chiếu iOS 17 chứ không đoán tên tag |
| iOS 17 / Safari 17 gốc | Đối chứng cho fixture đích | Tham chiếu tính năng, không dùng chuỗi UA làm bằng chứng phiên bản engine |
| Web Port iOS 6.1 | Tham khảo cách thu hẹp phạm vi và khôi phục | Khác thế hệ WebKit, kiến trúc và ranh giới tiến trình; không dùng như patch nền |

## Đối chiếu xnew hiện tại

- [IOSVersionHooks.x](TLinkIOSTweak/IOSVersionHooks.x): 532–538 là mặc định token Mobile/build và đồng bộ UA; 630–631 là chú thích về WebKit cũ; 1457–1475 và 1484 trở đi là hai adapter khác nhau cho header và Safari. Đây là hành vi mã nguồn, không phải kết quả chạy thiết bị.
- [PATCH-5C](docs/audit-implementation/PATCH-5C-ua-adapter-delegation-and-request-fast-path.md) mô tả adapter và ranh giới xử lý. Các test adapter cũ không chứng minh hiệu lực của một bản engine port hay mọi đường gửi request.
- Bản kiểm thử đầu tiên vô hiệu các hook UA của xnew trong phạm vi app thử. Khi tích hợp, mỗi bề mặt chỉ có một nơi quyết định giá trị; cấu hình chủ ứng dụng hoặc Safari vẫn có thể ảnh hưởng con đường cuối. Không dùng shim JS để biến một ca thất bại thành ca đạt, và không đổi các ngoại lệ bảo mật/đăng nhập hiện có.

## Work breakdown và cổng quyết định

| ID | Phụ thuộc | Việc chính / đầu ra | Cổng để tiếp tục |
| --- | --- | --- | --- |
| P0. Khóa đích | Không | Hồ sơ gồm model/kiến trúc, build OS, trạng thái máy thử, Xcode/SDK, commit ứng viên 16 và 17, cách phục hồi và kho test riêng. Lưu manifest build với SHA, preset và hash đầu ra. | G0: Có thiết bị hoặc lane thử phù hợp, baseline có thể lặp lại, có phương án khôi phục đã thử bằng dữ liệu giả. Chưa có máy chỉ được làm phân tích/build, không ghi pass cho thiết bị. |
| P1. Đối chứng và kiểm tra kiến trúc host/helper | P0 | Rebuild đúng cặp Playground 16.x; phân biệt thư viện app với WebContent, Networking, GPU nếu dùng. Ghi nhận nguồn gốc/revision từng thành phần, khởi chạy, shutdown và lưu trữ. | G1: Có đường thử dùng được **trọn bộ** engine trong phạm vi kiểm soát và giữ nguyên bảo vệ; không coi app tạo WKWebView là bằng chứng chọn được WebKit mới. Nếu chỉ thay được host, không tiến sang Safari. |
| P2. Kiểm kê chênh lệch | P0, song song P1 | Diff source 16→17 theo JavaScriptCore, WebCore, WebKit/UIProcess và helper; tổng hợp lỗi thành SDK/API, ABI, build/link, IPC, lifecycle, storage, media/GPU. Tạo backlog có ID, dự kiến tác động, ca hồi quy và người xác nhận. | G2: Các thành phần đích build/link cùng revision, không unresolved blocker. Stub trả thành công giả cho API hệ thống không được tính đạt. Phụ thuộc không bắt buộc phải có fallback minh bạch hoặc được đánh dấu không hỗ trợ. |
| P3. Engine 17 trong app thử | P1–P2 | Bản thử không dùng dữ liệu cá nhân; nạp app, trang cục bộ và JavaScript, xác thực revision từng tiến trình, rồi tiến tới HTTPS, input và khôi phục sau lỗi. Mốc thử ban đầu: 10 cold launches và 3 vòng tái tạo WebContent không lỗi; không coi đây là chứng nhận độ ổn định phát hành. So với máy gốc 16 và máy tham chiếu 17. | G3: Fixture WebCore + JavaScriptCore khác biệt thực sự chạy; không trộn component, không crash/treo hệ thống, không mất hoặc chạm dữ liệu đối chứng. Không có cơ chế im lặng rơi về engine gốc rồi báo thành công. |
| P4. UA, tương thích web và hồi quy | P3 | Nghiệm thu chính sách UA ở cả native và mạng bằng ma trận bên dưới; xác minh tính năng web đích. Cố định hồ sơ và chế độ khi so kết quả. | G4: Không lệch UA ngoài dự kiến trên các đường bắt buộc; tác vụ đích chạy; khác biệt, fallback và mục chưa thử được ghi tên. Không dùng UA làm bằng chứng của G3. |
| P5. Thử với MobileSafari | P4, chỉ khi cần Safari tích hợp | Audit API riêng, tab/process, chế độ Safari và kho dữ liệu. Tích hợp riêng trên thiết bị dành cho thử nghiệm, không áp dụng toàn hệ thống. Chạy lại G3/G4 và nghiệm thu khôi phục. | G5: Phạm vi thử được kiểm chứng; Safari đạt hồi quy, không ảnh hưởng app ngoài scope; có thể tắt và quay lại bản gốc. Không đạt thì giữ sản phẩm ở app thử và ghi nguyên nhân. |
| P6. Quyết định tiếp tục | P4 hoặc P5 | Báo cáo triage và quyết định: giữ app riêng, tiếp tục tích hợp Safari, backport phần hẹp, hoặc dừng. Bàn giao manifest, patch list, test matrix, log đã lọc và giới hạn phát hành. | Không gọi là dùng hằng ngày nếu build chưa được bảo trì, kiểm tra bảo mật hoặc khôi phục chưa đạt. |

### P1 / G1: dyld, shared cache và nguồn gốc framework nạp thực tế

[WebKitPlayground](https://github.com/Lessica/WebKitPlayground#how-to-use) liệt kê thay đổi ở dyld để `DYLD_FRAMEWORK_PATH` hoạt động với **dyld shared cache (DSC)** là điều kiện của cách triển khai mà repo mô tả. Đây là **phụ thuộc môi trường nạp**, tách khỏi patch mã nguồn WebKit: build thành công và đặt framework trên máy không đồng nghĩa tiến trình đã dùng bản vừa build. Biến này cung cấp đường tìm framework thay thế; nó không tự bảo đảm mọi phụ thuộc đã được định sẵn trong cache sẽ được phân giải lại.

**Đối chiếu mã:** Trong [`roothider.c`, nhánh `rh2.x_modify_white`](https://github.com/Lessica/Dopamine/blob/rh2.x_modify_white/BaseBin/dyldhook/src/roothider.c), phần bình luận về prebuilt loader mô tả một đường phụ thuộc có thể lấy thư viện trực tiếp từ DSC thay vì đi qua luồng tìm framework thay thế. Nhánh đó can thiệp ở tầng chọn framework để xử lý trường hợp này. Mã cũng ghi nhận nguy cơ cùng một framework được nhận diện bằng hai cách viết đường dẫn và bị nạp lặp. [Mã dyld công khai của Apple](https://github.com/apple-oss-distributions/dyld/blob/main/dyld/DyldProcessConfig.cpp) cũng phân biệt đường tìm framework với trạng thái loader dựng sẵn của app. Các nguồn này giải thích **tại sao có rủi ro**, không xác nhận fork chạy đúng trên mọi build iOS 16 hay đã nạp được WebKit 17 trên máy đích. Không suy mã `main` của Apple là đúng bản dyld của thiết bị.

| Phân loại | Dấu hiệu và quyết định |
| --- | --- |
| LOAD-BASELINE | Baseline 16.x dự kiến đã được build nhưng app vẫn dùng framework gốc: chưa qua G1. Chưa bắt đầu quy lỗi cho API/ABI của WebKit 17. |
| LOAD-MIXED | Host dùng build mới, nhưng WebContent/Networking hoặc helper GPU đang dùng bản hệ thống, hoặc có dấu hiệu nạp trùng: không đạt. Không lấy UA marker hay “trang mở được” để bỏ qua. |
| LOAD-UNKNOWN | Chưa xác định được revision hoặc dấu nhận dạng của một thành phần bắt buộc: ghi chưa xác minh, không báo pass. |
| PORT-COMPAT | Chỉ khi cả bộ build dự kiến đã được xác minh mà lỗi còn tồn tại, chuyển sang phân loại ABI/API/IPC hoặc hồi quy chức năng. |

**Bằng chứng G1:** Với baseline 16.x trong phạm vi thử đã được phê duyệt, ghi model/build OS, commit tham chiếu, hash artefact và danh sách định danh image thực nạp của app chủ, WebContent, Networking và GPU (nếu cấu hình dùng). So phạm vi thử với một app đối chứng ngoài scope và xác nhận trạng thái gốc sau hoàn nguyên. Tại G3, lặp lại yêu cầu nguồn gốc với **bộ WebKit 17**, không tái sử dụng kết luận từ baseline 16.x. Dùng marker UA như tín hiệu phụ, không dùng làm định danh từng tiến trình.

**Giới hạn:** Tài liệu chỉ ghi nhận hành vi và rủi ro của fork, không đưa thay đổi dyld vào xnew hoặc mặc định hóa cách triển khai toàn hệ thống. Nếu không có môi trường thử được phê duyệt, giữ được cơ chế bảo vệ, cô lập được cả bộ tiến trình và quay về baseline, ghi blocker **G1: môi trường nạp chưa đạt**. Vẫn có thể làm phần phân tích/build upstream; chưa đưa Safari lên thiết bị.

### Sổ chênh lệch bắt buộc ở P2

Mỗi dòng gồm: thành phần; phụ thuộc iOS mới; nơi gọi/bối cảnh; hành vi cần bảo toàn; block/bắt buộc hay tùy chọn; cách xử lý; test dương và test lỗi. Thứ tự xử lý: (1) build/link và ABI, (2) boot/IPC, (3) network/storage, (4) rendering/input, (5) media/GPU và tích hợp Safari. Ưu tiên API tương thích có hành vi tương đương hoặc cấu hình build được upstream hỗ trợ. Nếu phải làm yếu mô hình bảo mật mới chạy được, ghi blocker và dừng hướng đó.

### Quy tắc UA cho bản port

Engine chạy không có nghĩa là UA tự trở thành UA của iOS 17. [UserAgentIOS.mm của upstream](https://github.com/WebKit/WebKit/blob/main/Source/WebCore/platform/ios/UserAgentIOS.mm) hiện là đầu mối rà soát các nhánh phiên bản hệ thống, desktop và application name; phải đọc lại đúng revision 17 đã khóa trước khi quyết định thay đổi nào. Định nghĩa expected theo đúng host (Safari hay WKWebView) và chế độ; không suy Mobile/<build> từ số build OS. Nếu UA gốc đã đúng cho một ngữ cảnh, không viết đè không cần thiết. Tách bốn verdict: ENGINE, UA, WEB-FLOW, SAFARI. Thí dụ ENGINE PASS / UA FAIL / SAFARI NOT RUN là một kết quả hợp lệ, không phải port hoàn tất.

### Rollback và điều kiện dừng

- Tách store thử khỏi store bản gốc. Lưu cấu hình đối chứng, binary/source revision và log trước thay đổi; chụp trạng thái bằng dữ liệu tổng hợp. Không mở store của bản port bằng bản gốc như một cách rollback. Khi lỗi: dừng scope thử, khôi phục cấu hình đối chứng, mở lại app thử/bản gốc theo danh sách kiểm tra và xác nhận dữ liệu vẫn đọc được.
- Dừng ngay khi có lỗi ngoài phạm vi app thử, chạm dữ liệu thật, cần thay đổi bảo vệ hệ thống, IPC trộn phiên bản không kiểm soát được hoặc rollback không còn lặp lại được.
- Nếu cần dịch vụ/framework phụ thuộc iOS mới mà không thể bảo toàn hành vi trên iOS 16, ghi bằng chứng và chọn: giữ app riêng nếu vẫn đạt tác vụ, backport giới hạn vào nền 16.x nếu phù hợp, hoặc dừng. Không kéo nhánh full-port vô hạn do đã bỏ thời gian.
- Chỉ cân nhắc phạm vi rộng khi app thử và Safari đã đạt, có kế hoạch cập nhật lỗi bảo mật, có cơ chế thoát và người dùng đồng ý một đợt thử mới. Kế hoạch này không cấp phép triển khai.

### Ước lượng sơ bộ cho một kỹ sư có máy thử và Mac build

- P0–P1: 2–5 ngày công nếu đúng cặp Playground có thể lặp lại. Nếu không, coi pháp chứng build/khởi chạy là spike riêng, chưa hứa lịch port.
- Sau G1, dành 3–5 ngày công lập sổ chênh lệch và kiểm chứng blocker lớn nhất ở P2; **chốt lại ước lượng tại G2**. Astra ước tính kịch bản thuận lợi khoảng 25–47 ngày công cho toàn bộ gói app thử (P0–P4), không kể chờ thiết bị. Đây là khoảng để lập ngân sách nghiên cứu, không phải lịch giao; một phụ thuộc không thể tương thích có thể dừng hẳn nhánh full-port.
- P5 là hạng mục riêng, không cộng ngầm vào dự toán app thử. Khoảng ngân sách dự phòng 5–15+ ngày công; chỉ chốt sau khi kiểm kê Safari 16 và app thử đã đạt G4.
- Việc làm đầu tiên: khóa model/build iOS máy đích, tìm revision upstream xác thực, dựng manifest đối chứng 16.x và tạo danh sách câu hỏi G1. Chưa cần đo UA để mở các việc này.

## Ma trận nghiệm thu (không phải điều kiện bắt đầu nghiên cứu)

| Nhóm | Ca kiểm thử | Điều kiện đạt |
| --- | --- | --- |
| Engine thực | JavaScriptCore: Set.intersection với kết quả đúng; WebCore: popover mở/đóng bằng tương tác native; trên trang kiểm thử không polyfill | Ca chọn phải khác trên bản đối chứng iOS 16 và đúng trên iOS 17 tham chiếu; bản port đúng cả hành vi và provenance build |
| Lifecycle/IPC | Cold start, mở tab mới, reload liên tục, background/foreground, đóng WebContent bằng luồng chẩn đoán được phép và tải lại | Không crash, treo, lặp relaunch hay trộn khác revision; GPU chỉ nghiệm thu nếu phù hợp cấu hình, ghi rõ tính năng chưa hỗ trợ |
| Network | HTTPS hợp lệ, chứng chỉ lỗi bị từ chối; redirect; GET/POST; tải tài nguyên; fetch; kiểm tra lỗi mạng | Request đúng, navigation không treo; hành vi tin cậy và lỗi không yếu hơn bản đối chứng |
| Dữ liệu | Cookie, cache, localStorage, IndexedDB; thường và riêng tư; đóng/mở lại; origin khác trên máy chủ thử | Dữ liệu chỉ tồn tại trong phạm vi thiết kế; riêng tư/khác origin không rò; không ghi vào dữ liệu người dùng |
| Hiển thị/tương tác | Layout, viewport, cuộn, zoom, bàn phím, vùng chạm, trang dài, media theo thiết bị | Không hồi quy tác vụ bắt buộc; AV1/codec phụ thuộc phần cứng không dùng làm điều kiện đạt mặc định |
| UA nhiều bề mặt | Từ máy chủ thử: navigation đầu, từng hop redirect, iframe cùng/khác origin, resource, fetch/XHR, worker hoặc service worker nếu hỗ trợ. Từ JS: UA trang, frame và worker. Chạy trước/sau mở lại và chế độ desktop riêng | Với mỗi ca có expected theo hợp đồng và mode. Lệch ngoài dự kiến = FAIL; ngoại lệ có chủ đích phải ghi rõ. Không sửa JS để che lệch native, không giả định desktop và mobile phải giống nhau |
| Tính năng web đích | Một fixture chức năng do nhóm kiểm soát hoặc một ca được phép, có tiêu chí hoàn thành rõ | Tác vụ chạy thực sự, không chỉ nhận được chuỗi UA mới |
| Rollback | Thoát app, phục hồi cấu hình đối chứng, mở lại, xác nhận tiến trình và kho dữ liệu | Bản gốc lên bình thường; giữ nguyên dữ liệu đối chứng; không cần wipe/reset |

Khi ghi nhận kết quả, dùng cùng fixture cho iOS 16 nguyên bản, Playground 16.x, bản port và iOS 17 tham chiếu. Mỗi dòng ghi build OS, revision/build ID, phạm vi (app/Safari), mode, pass/fail/skip, lý do và link log. Không thu cookie, token hoặc URL nhạy cảm. Nếu có điều kiện, so median/p95 khởi động/tải trang và đỉnh bộ nhớ theo cùng máy và workload; ngưỡng chấp nhận chốt sau khi có mốc, không coi số mục tiêu là số đo đã có.

## Nguồn

- [WebKitPlayground: bảng tương thích và cơ chế xác minh](https://github.com/Lessica/WebKitPlayground#compatibility).
- [Web Port: ghi chép của tác giả về iOS 6.1](https://lululab.net/misc/web-port-engine-swap.md).
- [WebKit2: kiến trúc UI, WebContent và Networking](https://docs.webkit.org/Deep%20Dive/Architecture/WebKit2.html).
- [WebKit Features in Safari 17.0](https://webkit.org/blog/14445/webkit-features-in-safari-17-0/).
- [WebKit: mã nguồn và releases](https://github.com/WebKit/WebKit/releases).
