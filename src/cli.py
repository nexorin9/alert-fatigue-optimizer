"""
HIS告警疲劳分析系统 - 命令行入口

支持参数:
--log-path: 告警日志文件路径 (CSV/JSON)
--output-dir: 输出目录
--doctor-id: 分析特定医生
--dept: 分析特定科室
--format: 输出格式 (text/html/all)
--help: 显示帮助信息
--version: 显示版本信息
"""
import argparse
import logging
import sys
import os
from pathlib import Path
from datetime import datetime

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.engine import AlertFatigueEngine
from src.reports.text_report import TextReportGenerator
from src.reports.html_report import HTMLReportGenerator
from src.reports.optimizer_report import OptimizerReportGenerator
from src.config import OUTPUT_DIR, LOG_PATH

__version__ = "1.0.0"

# 配置日志
logger = logging.getLogger(__name__)


def _setup_logger(verbose: bool = False):
    """设置日志记录器"""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )


def parse_args(args=None):
    """解析命令行参数"""
    parser = argparse.ArgumentParser(
        prog="alert-fatigue-optimizer",
        description="HIS告警疲劳指数与阈值自优化器 - 减少无效告警，缓解临床决策支持系统中的告警疲劳问题",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  # 分析默认数据，输出文本报告
  python -m src.cli

  # 分析指定日志文件
  python -m src.cli --log-path data/sample_alert_log.csv

  # 生成HTML报告
  python -m src.cli --format html

  # 分析特定医生
  python -m src.cli --doctor-id D001

  # 分析特定科室
  python -m src.cli --dept 内科

  # 生成所有格式报告到指定目录
  python -m src.cli --log-path data/sample_alert_log.csv --output-dir output --format all
"""
    )

    parser.add_argument(
        "--log-path",
        type=str,
        default=LOG_PATH,
        help=f"告警日志文件路径 (CSV/JSON)，默认: {LOG_PATH}"
    )

    parser.add_argument(
        "--output-dir",
        type=str,
        default=OUTPUT_DIR,
        help=f"输出目录，默认: {OUTPUT_DIR}"
    )

    parser.add_argument(
        "--doctor-id",
        type=str,
        help="分析特定医生（医生工号）"
    )

    parser.add_argument(
        "--dept",
        type=str,
        help="分析特定科室"
    )

    parser.add_argument(
        "--format",
        type=str,
        choices=["text", "html", "all"],
        default="text",
        help="输出格式: text(文本报告), html(HTML报告), all(全部)，默认: text"
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}"
    )

    parser.add_argument(
        "--verbose",
        action="store_true",
        help="显示详细日志信息"
    )

    return parser.parse_args(args)


def ensure_output_dir(output_dir: str) -> Path:
    """确保输出目录存在"""
    path = Path(output_dir)
    path.mkdir(parents=True, exist_ok=True)
    return path


def run_analysis(args):
    """
    执行分析并生成报告

    Args:
        args: 解析后的命令行参数

    Returns:
        分析结果字典
    """
    # 检查数据文件是否存在
    log_path = Path(args.log_path)
    if not log_path.exists():
        logger.error(f"告警日志文件不存在: {args.log_path}")
        raise FileNotFoundError(f"告警日志文件不存在: {args.log_path}")

    logger.info(f"正在加载告警日志: {args.log_path}")
    logger.info(f"输出目录: {args.output_dir}")

    # 初始化引擎
    engine = AlertFatigueEngine(log_path=str(log_path))

    # 运行全量分析
    logger.info("正在执行全量分析...")
    result = engine.run_full_analysis()

    logger.info(f"分析完成，发现 {result['summary']['total_doctors']} 名医生，"
                f"{result['summary']['total_alerts']} 条告警记录")

    return engine, result


def generate_text_report(engine: AlertFatigueEngine, args) -> str:
    """生成文本报告"""
    profiler = engine.get_profiler()
    ranker = engine.get_ranker()
    clusterer = engine.get_clusterer()
    optimizer = engine.get_optimizer()
    alert_logs = engine.get_alert_logs()

    profiles = {}
    if profiler:
        for doctor_id in profiler.get_all_doctor_ids():
            profile = profiler.get_profile(doctor_id)
            if profile:
                profiles[doctor_id] = profile

    text_gen = TextReportGenerator(
        alert_logs=alert_logs,
        profiles=profiles,
        ranker=ranker,
        clusterer=clusterer,
        optimizer=optimizer
    )

    if args.doctor_id:
        return text_gen.generate_doctor_report(args.doctor_id)
    elif args.dept:
        return text_gen.generate_dept_report(args.dept)
    else:
        return text_gen.generate_overall_report()


def generate_html_report(engine: AlertFatigueEngine, args) -> str:
    """生成HTML报告"""
    profiler = engine.get_profiler()
    ranker = engine.get_ranker()
    clusterer = engine.get_clusterer()
    optimizer = engine.get_optimizer()
    alert_logs = engine.get_alert_logs()

    # 构建profiles字典
    profiles = {}
    if profiler:
        for doctor_id in profiler.get_all_doctor_ids():
            profile = profiler.get_profile(doctor_id)
            if profile:
                profiles[doctor_id] = profile

    html_gen = HTMLReportGenerator(
        alert_logs=alert_logs,
        profiles=profiles,
        ranker=ranker,
        clusterer=clusterer,
        optimizer=optimizer
    )

    if args.doctor_id:
        return html_gen.generate_doctor_html(args.doctor_id)
    else:
        return html_gen.generate_overall_html()


def generate_optimizer_report(engine: AlertFatigueEngine, args) -> str:
    """生成阈值优化建议报告"""
    profiler = engine.get_profiler()
    optimizer = engine.get_optimizer()
    alert_logs = engine.get_alert_logs()

    profiles = {}
    if profiler:
        for doctor_id in profiler.get_all_doctor_ids():
            profile = profiler.get_profile(doctor_id)
            if profile:
                profiles[doctor_id] = profile

    opt_gen = OptimizerReportGenerator(
        alert_logs=alert_logs,
        profiles=profiles,
        optimizer=optimizer
    )

    if args.doctor_id:
        return opt_gen.generate_formatted_doctor_report(args.doctor_id)
    elif args.dept:
        return opt_gen.generate_formatted_dept_report(args.dept)
    else:
        return opt_gen.generate_formatted_system_report()


def save_report(content: str, output_dir: Path, filename: str):
    """保存报告到文件"""
    output_path = output_dir / filename
    try:
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(content)
        logger.info(f"报告已保存: {output_path}")
    except IOError as e:
        logger.error(f"保存报告失败: {output_path}, 错误: {e}")
        raise


def main(args=None):
    """主入口函数"""
    args = parse_args(args)

    # 配置日志
    _setup_logger(args.verbose)

    try:
        logger.info("=" * 60)
        logger.info("HIS告警疲劳指数与阈值自优化器启动")
        logger.info("=" * 60)

        # 确保输出目录存在
        output_dir = ensure_output_dir(args.output_dir)

        # 执行分析
        engine, result = run_analysis(args)

        # 根据格式生成报告
        if args.format in ["text", "all"]:
            logger.info("生成文本报告...")
            text_report = generate_text_report(engine, args)

            if args.format == "text" and not args.format == "all":
                # 直接输出到 stdout
                print("\n" + text_report)
            else:
                # 保存到文件
                if args.doctor_id:
                    filename = f"doctor_{args.doctor_id}_report.txt"
                elif args.dept:
                    filename = f"dept_{args.dept}_report.txt"
                else:
                    filename = "overall_report.txt"
                save_report(text_report, output_dir, filename)

        if args.format in ["html", "all"]:
            logger.info("生成HTML报告...")
            html_report = generate_html_report(engine, args)

            if args.doctor_id:
                filename = f"doctor_{args.doctor_id}_report.html"
            elif args.dept:
                filename = f"dept_{args.dept}_report.html"
            else:
                filename = "overall_report.html"
            save_report(html_report, output_dir, filename)

        if args.format in ["all"]:
            logger.info("生成阈值优化建议报告...")
            opt_report = generate_optimizer_report(engine, args)

            if args.doctor_id:
                filename = f"doctor_{args.doctor_id}_optimizer.txt"
            elif args.dept:
                filename = f"dept_{args.dept}_optimizer.txt"
            else:
                filename = "system_optimizer.txt"
            save_report(opt_report, output_dir, filename)

        logger.info("=" * 60)
        logger.info("分析完成!")
        logger.info("=" * 60)
        return 0

    except FileNotFoundError as e:
        logger.error(f"文件未找到: {e}")
        return 1
    except Exception as e:
        logger.error(f"分析失败: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())