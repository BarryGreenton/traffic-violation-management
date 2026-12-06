<script>
export default {}
</script>

<style>
page {
  background: #edf2f2;
  color: #183039;
  font-family: "Microsoft YaHei", "PingFang SC", system-ui, sans-serif;
  font-size: 14px;
}
* { box-sizing: border-box; }
button { font-family: inherit; margin: 0; }
button::after { border: 0; }
.btn { display: inline-flex; align-items: center; justify-content: center; gap: 6px; padding: 7px 13px; border-radius: 8px; background: #e5eeee; color: #153a42; font-size: 13px; line-height: 22px; border: 1px solid #d3e2e4; white-space: normal; }
.btn.primary { background: #126766; color: #fff; border-color: #126766; }
.btn.danger { color: #a02c33; background: #fff1ef; border-color: #f0d4d2; }
.btn.light { background: #25454c; color: #f3faff; border-color: #406068; }
.btn[disabled] { opacity: .54; }
.card { background: #fff; border: 1px solid #dce6e7; border-radius: 13px; padding: 19px; min-width: 0; }
.stack { display: flex; flex-direction: column; gap: 14px; }
.row { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
.between { justify-content: space-between; }
.muted { color: #536971; }
.caption { font-size: 12px; color: #536971; line-height: 1.65; }
.heading { font-size: 17px; font-weight: 700; color: #183039; display: block; }
.empty { padding: 23px 8px; color: #536971; }
.pill { display: inline-block; padding: 3px 9px; border-radius: 6px; background: #e1edee; color: #155458; font-weight: 650; font-size: 12px; line-height: 1.6; }
.pill.warning { background: #fcf1da; color: #81510b; }
.pill.error { background: #fae6e5; color: #8f3131; }
.pill.success { background: #e2f0e9; color: #246248; }
.field { background: #f6f9f9; border: 1px solid #cedde0; min-width: 0; border-radius: 7px; padding: 10px 11px; width: 100%; height: 42px; color: #183039; font-size: 14px; }
textarea.field { height: 105px; }
.notice { background: #e1f1ed; color: #1b524d; border-radius: 8px; padding: 12px; line-height: 1.55; }
.notice.error { background: #fcebe8; color: #902a2a; }
.mono { font-family: Consolas, SFMono-Regular, monospace; }
</style>
