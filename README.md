# Instagram & YouTube Viral Analysis

Offline Python 3.9+ analysis engine. No external API or package required. Import actual CSV observations from your own analytics exports or authorized data sources. No live scraping, reach prediction, or automatic posting.

```sh
python viral_analysis.py --self-test
python viral_analysis.py metrics.csv --output report.json
```

Use the provided header template. Required fields: platform, account, post_id, format, published_at, observed_at, source. Timestamps require timezone offsets. Instagram formats: carousel, reel, image. YouTube: short, video. Optional numeric metrics remain blank if unavailable; do not substitute zero for missing data.

The engine compares each post with earlier posts on the same account, platform, format and observation-age bucket. Default minimum is five peers. Carousel/image comparison uses reach; video uses views. Relative multiple = metric / previous-post median. Instagram engagement uses reach as denominator, YouTube uses views. Rates are fractions. Average watch fraction may exceed 1 for looping videos and is not a retention curve. Comparison buckets are approximate, not causal evidence; platform definitions can differ. Source labels are supplied by users, not independently verified.

## 한국어

인스타 카드뉴스·릴스, 유튜브 쇼츠·일반 영상 분석용 독립 모듈입니다. 저장·공유·좋아요·댓글·팔로워/구독자 전환, 시간당 조회수, 평균 시청 비율 및 계정별 기준 대비 성과를 계산합니다. 훅·커버·CTA·주제는 사용자가 기록한 텍스트로 보존합니다. 실제 자료 없이는 결과를 생성하지 않으며 바이럴을 보장하지 않습니다.

Tests included; actual execution not yet verified. Original source and documentation are available under the [MIT License](LICENSE). Third-party fonts, services, logos and user-provided data are not relicensed.

## Turn analytics into cards

Use [Card News Studio](https://github.com/siyh0514-wq/muea.v) to convert a selected observation from the report into a story JSON and render it offline or in Figma. No metrics are automatically fetched and no outcomes are guaranteed.
