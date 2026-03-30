"""
性能基准测试脚本
测试100,000条记录的加载和分析性能
"""
import sys
import time
import random
import logging
from pathlib import Path
from datetime import datetime, timedelta

# Disable all logging before imports
logging.basicConfig(level=logging.CRITICAL)
for logger_name in ['src.data_loader', 'src.engine', 'src.profiler',
                     'src.bayesian_optimizer', 'src.clusterer',
                     'src.ranker', 'src.fatigue_index']:
    logging.getLogger(logger_name).setLevel(logging.CRITICAL)

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from src.data_loader import AlertDataLoader
from src.profiler import DoctorProfileBuilder
from src.bayesian_optimizer import ThresholdOptimizer
from src.clusterer import DoctorClusterer
from src.ranker import AlertTypeRanker
from src.fatigue_index import AlertFatigueIndex


def generate_large_dataset(num_records: int = 100000, output_path: str = None):
    """生成大规模测试数据集"""
    from data.generate_mock_data import (
        DEPARTMENTS, DOCTORS, ALERT_TYPES, DOCTOR_PROFILES,
        DOCTOR_RESPONSE_PROFILES, DEVICE_IDS, generate_timestamp,
        generate_response_time, generate_alert_content, generate_alert_id
    )
    import csv

    start_date = datetime.now() - timedelta(days=30)  # 30天数据
    records = []
    alert_index = 1

    # Pre-calculate weights
    alert_type_weights = [0.15, 0.15, 0.12, 0.18, 0.12, 0.10, 0.10, 0.08]

    # To get 100k records in 30 days, we need ~3333 records/day or ~139/hour average
    while alert_index <= num_records:
        for day_offset in range(30):
            for hour in range(24):
                if 8 <= hour <= 18:
                    base_count = random.randint(120, 200)
                elif 18 <= hour <= 22:
                    base_count = random.randint(60, 100)
                else:
                    base_count = random.randint(30, 60)

                for _ in range(base_count):
                    if alert_index > num_records:
                        break

                    alert_type_choice = random.choices(
                        [at[0] for at in ALERT_TYPES],
                        weights=alert_type_weights,
                        k=1
                    )[0]
                    alert_type_info = next(at for at in ALERT_TYPES if at[0] == alert_type_choice)
                    doctor = random.choice(DOCTORS)
                    profile = DOCTOR_PROFILES[doctor["doctor_id"]]
                    response_rate = DOCTOR_RESPONSE_PROFILES[profile]["response_rate"]

                    if alert_type_info[2] >= 3:
                        responded = random.random() < (response_rate + 0.1)
                    else:
                        responded = random.random() < response_rate

                    response_time = generate_response_time(profile, responded)
                    device_id = random.choice(DEVICE_IDS)
                    timestamp = generate_timestamp(start_date, day_offset, hour)
                    alert_content = generate_alert_content(alert_type_choice)

                    records.append({
                        "alert_id": generate_alert_id(alert_type_choice, alert_index),
                        "alert_type": alert_type_choice,
                        "doctor_id": doctor["doctor_id"],
                        "dept": doctor["dept"],
                        "timestamp": timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                        "responded": "true" if responded else "false",
                        "response_time": f"{response_time:.1f}" if response_time > 0 else "",
                        "severity": alert_type_info[2],
                        "alert_content": alert_content,
                        "device_id": device_id if device_id else "",
                    })
                    alert_index += 1

                if alert_index > num_records:
                    break
            if alert_index > num_records:
                break
        if alert_index > num_records:
            break

    records = records[:num_records]

    if output_path:
        output_path_obj = Path(output_path)
        output_path_obj.parent.mkdir(parents=True, exist_ok=True)
        fieldnames = [
            "alert_id", "alert_type", "doctor_id", "dept", "timestamp",
            "responded", "response_time", "severity", "alert_content", "device_id"
        ]
        with open(output_path_obj, 'w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(records)
        print(f"Generated {len(records)} records to {output_path}")

    return records


def benchmark_data_loading(log_path: str):
    """Benchmark data loading"""
    print("\n=== Data Loading Benchmark ===")
    times = []
    for i in range(3):
        start = time.time()
        loader = AlertDataLoader(log_path)
        data = loader.load_csv(log_path)
        elapsed = time.time() - start
        times.append(elapsed)
        print(f"  Run {i+1}: {elapsed:.3f}s ({len(data)} records)")

    avg_time = sum(times) / len(times)
    print(f"  Average: {avg_time:.3f}s")
    return avg_time, data


def benchmark_profiler(alert_logs):
    """Benchmark profiler"""
    print("\n=== Profiler Benchmark ===")
    times = []
    for i in range(3):
        start = time.time()
        profiler = DoctorProfileBuilder(alert_logs)
        profiles = profiler.build_profiles()
        elapsed = time.time() - start
        times.append(elapsed)
        print(f"  Run {i+1}: {elapsed:.3f}s ({len(profiles)} profiles)")

    avg_time = sum(times) / len(times)
    print(f"  Average: {avg_time:.3f}s")
    return avg_time, profiler


def benchmark_full_analysis(alert_logs):
    """Benchmark full analysis"""
    print("\n=== Full Analysis Benchmark ===")

    # Benchmark each component separately
    times_profiler = []
    times_optimizer = []
    times_ranker = []
    times_fatigue = []
    times_clusterer = []

    for i in range(3):
        # Profiler
        start = time.time()
        profiler = DoctorProfileBuilder(alert_logs)
        profiler.build_profiles()
        times_profiler.append(time.time() - start)

        # Optimizer (update from profiles)
        start = time.time()
        optimizer = ThresholdOptimizer()
        for doctor_id, profile in profiler._profiles.items():
            for alert_type, rate in profile.alert_type_response_rate.items():
                count = profile.alert_type_count.get(alert_type, 0)
                if count > 0:
                    responses = int(rate * count)
                    non_responses = count - responses
                    optimizer.update_observations(doctor_id, alert_type, responses, non_responses)
        times_optimizer.append(time.time() - start)

        # Ranker
        start = time.time()
        ranker = AlertTypeRanker()
        ranker.add_logs(alert_logs)
        times_ranker.append(time.time() - start)

        # Fatigue index
        start = time.time()
        fatigue = AlertFatigueIndex()
        fatigue.add_logs(alert_logs)
        times_fatigue.append(time.time() - start)

        # Clusterer
        start = time.time()
        clusterer = DoctorClusterer(alert_logs, n_clusters=5)
        times_clusterer.append(time.time() - start)

    print(f"  Profiler:  {sum(times_profiler)/3:.3f}s avg")
    print(f"  Optimizer: {sum(times_optimizer)/3:.3f}s avg")
    print(f"  Ranker:    {sum(times_ranker)/3:.3f}s avg")
    print(f"  Fatigue:   {sum(times_fatigue)/3:.3f}s avg")
    print(f"  Clusterer: {sum(times_clusterer)/3:.3f}s avg")

    total = (sum(times_profiler) + sum(times_optimizer) + sum(times_ranker) +
             sum(times_fatigue) + sum(times_clusterer)) / 3
    print(f"  Total: {total:.3f}s")
    return total


def main():
    # Generate 100k records
    print("=== HIS Alert Fatigue Optimizer - Performance Benchmark ===")
    print("Generating 100,000 records...")
    data_path = Path("data/benchmark_100k.csv")

    if data_path.exists():
        print(f"Using existing benchmark data: {data_path}")
    else:
        generate_large_dataset(100000, str(data_path))

    # Benchmark data loading
    load_time, data = benchmark_data_loading(str(data_path))

    # Benchmark profiler
    profiler_time, profiler = benchmark_profiler(data)

    # Benchmark full analysis
    analysis_time = benchmark_full_analysis(data)

    # Print summary
    print("\n" + "="*50)
    print("PERFORMANCE BENCHMARK SUMMARY")
    print("="*50)
    print(f"Data Loading:  {load_time:.3f}s")
    print(f"Profiler:     {profiler_time:.3f}s")
    print(f"Full Analysis: {analysis_time:.3f}s")
    print(f"Total:         {load_time + profiler_time + analysis_time:.3f}s")

    # Check if within target
    if analysis_time < 10:
        print(f"\n[OK] Performance target met: core analysis <10s (actual: {analysis_time:.3f}s)")
    else:
        print(f"\n[WARN] Performance target NOT met: core analysis <10s (actual: {analysis_time:.3f}s)")

    return {
        "load_time": load_time,
        "profiler_time": profiler_time,
        "analysis_time": analysis_time,
        "total_time": load_time + profiler_time + analysis_time
    }


if __name__ == "__main__":
    main()