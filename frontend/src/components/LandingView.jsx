import { useState } from "react";
import { Icon } from "./Icons";

export function LandingView({
  booksCount,
  onStartNew,
  onOpenLibrary,
  onOpenReaderPreview,
  runtimeModel,
  needsLogin = false,
}) {
  const [previewTab, setPreviewTab] = useState("translation");

  return (
    <div className="nt-landing">
      <header className="nt-landing-nav">
        <div className="nt-landing-nav-inner">
          <button
            className="nt-wordmark"
            onClick={onOpenLibrary}
            translate="no"
            type="button"
          >
            <span className="nt-wordmark-dark">trans</span>
            <span className="nt-wordmark-accent">weave.</span>
          </button>

          <nav className="nt-landing-links" aria-label="Điều hướng giới thiệu">
            <a href="#nt-features">Tính năng</a>
            <a href="#nt-workflow">Quy trình</a>
            <button
              className="nt-link-btn"
              onClick={onOpenReaderPreview}
              type="button"
            >
              Không gian đọc
            </button>
          </nav>

          <div className="nt-landing-actions">
            <button
              className="nt-btn nt-btn-outline"
              onClick={onOpenLibrary}
              type="button"
            >
              {needsLogin
                ? "Đăng nhập"
                : booksCount > 0
                  ? `Tủ sách (${booksCount})`
                  : "Mở tủ sách"}
            </button>
            <button
              className="nt-btn nt-btn-primary"
              onClick={onStartNew}
              type="button"
            >
              Bắt đầu dịch
            </button>
          </div>
        </div>
      </header>

      <main className="nt-landing-body">
        <section className="nt-hero-grid">
          <div className="nt-hero-copy">
            <span className="nt-eyebrow">YOUR STORY, IN YOUR LANGUAGE</span>
            <h1 className="nt-hero-title">
              Dịch tiểu thuyết.
              <br />
              Giữ trọn giọng kể.
            </h1>
            <p className="nt-hero-desc">
              Một không gian dịch Anh – Việt được xây dựng cho những câu chuyện
              dài: hiểu ngữ cảnh, nhớ cách xưng hô và giữ thuật ngữ nhất quán
              qua từng chương.
            </p>
            <div className="nt-hero-cta">
              <button
                className="nt-btn nt-btn-primary nt-btn-lg"
                onClick={onStartNew}
                type="button"
              >
                {booksCount > 0 ? "Tạo dự án mới" : "Bắt đầu dự án đầu tiên"}
              </button>
              <a className="nt-btn nt-btn-outline nt-btn-lg" href="#nt-features">
                Khám phá cách hoạt động
              </a>
            </div>
            <p className="nt-hero-footnote">
              Dán văn bản hoặc tải tệp .txt · Tập trung vào bản dịch dài · Chạy
              mô hình cục bộ <span translate="no">{runtimeModel}</span>
            </p>
          </div>

          <div className="nt-preview-card" aria-label="Xem trước giao diện dịch">
            <div className="nt-preview-top">
              <div className="nt-preview-dots" aria-hidden="true">
                <span className="dot-coral" />
                <span className="dot-amber" />
                <span className="dot-green" />
              </div>
              <strong className="nt-preview-book">The Clockmaker&apos;s Secret</strong>
              <span className="nt-pill nt-pill-lavender">Đang dịch</span>
            </div>

            {previewTab === "translation" && (
              <div className="nt-preview-split">
                <div className="nt-preview-col">
                  <span className="nt-col-kicker">ENGLISH · SOURCE</span>
                  <p className="nt-serif-sample">
                    The rain had stopped, but the old clocktower still whispered
                    with the memory of thunder. Evelyn brushed the dust from the
                    brass dial.
                  </p>
                </div>
                <div className="nt-preview-col">
                  <span className="nt-col-kicker nt-kicker-accent">
                    TIẾNG VIỆT · BẢN DỊCH
                  </span>
                  <p className="nt-serif-sample">
                    Mưa đã tạnh, nhưng tòa tháp đồng hồ cổ vẫn còn thì thầm dư
                    âm của sấm sét. Evelyn phủi lớp bụi trên mặt số bằng đồng.
                  </p>
                </div>
              </div>
            )}

            {previewTab === "context" && (
              <div className="nt-preview-context-list">
                <div>
                  <span className="nt-col-kicker">THUẬT NGỮ</span>
                  <p>
                    <strong>clocktower</strong> → tòa tháp đồng hồ cổ ·{" "}
                    <strong>brass dial</strong> → mặt số bằng đồng
                  </p>
                </div>
                <div>
                  <span className="nt-col-kicker nt-kicker-accent">
                    XƯNG HÔ NHÂN VẬT
                  </span>
                  <p>
                    <strong>Evelyn → Thomas</strong> = em / anh ·{" "}
                    <strong>Evelyn (ngôi 3)</strong> = cô
                  </p>
                </div>
              </div>
            )}

            {previewTab === "history" && (
              <div className="nt-preview-context-list">
                <div>
                  <span className="nt-col-kicker">KIỂM SOÁT HẬU KỲ</span>
                  <p>
                    Mọi bản dịch AI đều có thể chỉnh sửa trực tiếp, lưu tức thì
                    và dùng câu đã duyệt làm ngữ cảnh nối mạch cho chương sau.
                  </p>
                </div>
              </div>
            )}

            <div className="nt-preview-ai-note">
              <Icon name="sparkles" size={14} />
              <span>
                AI nhận diện 3 thuật ngữ và 2 quan hệ xưng hô trong đoạn này.
              </span>
            </div>

            <div className="nt-preview-tabs">
              <button
                className={previewTab === "translation" ? "active" : ""}
                onClick={() => setPreviewTab("translation")}
                type="button"
              >
                Bản dịch
              </button>
              <span aria-hidden="true">·</span>
              <button
                className={previewTab === "context" ? "active" : ""}
                onClick={() => setPreviewTab("context")}
                type="button"
              >
                Ngữ cảnh
              </button>
              <span aria-hidden="true">·</span>
              <button
                className={previewTab === "history" ? "active" : ""}
                onClick={() => setPreviewTab("history")}
                type="button"
              >
                Biên tập
              </button>
            </div>
          </div>
        </section>

        <section className="nt-features-section" id="nt-features">
          <div className="nt-section-intro" id="nt-workflow">
            <h2>Một bản dịch tốt bắt đầu từ ngữ cảnh tốt.</h2>
            <p>
              Không chỉ chuyển ngữ từng câu. TransWeave giúp bạn duy trì tính
              nhất quán của cả câu chuyện.
            </p>
          </div>

          <div className="nt-feature-cards">
            <article className="nt-feature-card">
              <div className="nt-feature-badge nt-badge-lavender">Aa</div>
              <h3>Dịch theo cách bạn viết</h3>
              <p>
                Dán văn bản hoặc nhập tệp .txt. Làm việc với bản gốc và bản dịch
                trong cùng một không gian song ngữ.
              </p>
            </article>

            <article className="nt-feature-card">
              <div className="nt-feature-badge nt-badge-peach">
                <Icon name="sparkles" size={16} />
              </div>
              <h3>AI nhớ ngữ cảnh</h3>
              <p>
                Quét thuật ngữ, tên riêng, quan hệ nhân vật và cách xưng hô ở
                cấp chương hoặc toàn truyện trước khi dịch.
              </p>
            </article>

            <article className="nt-feature-card">
              <div className="nt-feature-badge nt-badge-lavender">文</div>
              <h3>Đọc liền mạch</h3>
              <p>
                Mở bản hoàn thành trong giao diện đọc riêng với font Literata,
                cỡ chữ và 3 chế độ màu, tập trung vào nhịp truyện.
              </p>
            </article>
          </div>
        </section>
      </main>
    </div>
  );
}
