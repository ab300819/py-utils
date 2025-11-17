#!/usr/bin/env python3
"""
aria2 控制文件分析工具
用于解析 .aria2 文件并生成详细的下载状态报告

https://aria2.github.io/manual/en/html/technical-notes.html#control-file-aria2-format
"""

import os
import struct
import sys
from datetime import datetime


class Aria2Analyzer:
    """aria2 控制文件分析器"""

    def __init__(self, filepath):
        self.filepath = filepath
        self.data = None
        self.version = None
        self.extension = None
        self.info_hash_length = None
        self.info_hash = None
        self.piece_length = None
        self.total_length = None
        self.upload_length = None
        self.bitfield_length = None
        self.bitfield = None
        self.num_inflight_pieces = None
        self.bitfield_offset = None

    def read_file(self):
        """读取 aria2 文件"""
        try:
            with open(self.filepath, 'rb') as f:
                self.data = f.read()
            return True
        except FileNotFoundError:
            print(f"错误: 文件不存在 '{self.filepath}'")
            return False
        except Exception as e:
            print(f"错误: 读取文件失败 - {e}")
            return False

    def parse(self):
        """解析 aria2 文件结构"""
        if not self.data or len(self.data) < 10:
            print("错误: 文件内容不完整")
            return False

        try:
            offset = 0

            # 1. 解析 VERSION (2 bytes, 偏移 0-2)
            self.version = struct.unpack('>H', self.data[offset:offset+2])[0]
            offset += 2

            # 2. 解析 EXTENSION (4 bytes, 偏移 2-6)
            self.extension = struct.unpack('>I', self.data[offset:offset+4])[0]
            offset += 4

            # 3. 解析 INFO HASH LENGTH (4 bytes, 偏移 6-10)
            self.info_hash_length = struct.unpack('>I',
                                                   self.data[offset:offset+4])[0]
            offset += 4

            # 4. 解析 INFO HASH (可变长度)
            if self.info_hash_length > 0:
                if len(self.data) < offset + self.info_hash_length:
                    print("错误: INFO HASH 数据不完整")
                    return False
                self.info_hash = self.data[offset:offset+self.info_hash_length]
                offset += self.info_hash_length

            # 5. 解析 PIECE LENGTH (4 bytes)
            if len(self.data) < offset + 4:
                print("错误: PIECE LENGTH 数据不完整")
                return False
            self.piece_length = struct.unpack('>I',
                                               self.data[offset:offset+4])[0]
            offset += 4

            # 6. 解析 TOTAL LENGTH (8 bytes)
            if len(self.data) < offset + 8:
                print("错误: TOTAL LENGTH 数据不完整")
                return False
            self.total_length = struct.unpack('>Q',
                                               self.data[offset:offset+8])[0]
            offset += 8

            # 7. 解析 UPLOAD LENGTH (8 bytes)
            if len(self.data) < offset + 8:
                print("错误: UPLOAD LENGTH 数据不完整")
                return False
            self.upload_length = struct.unpack('>Q',
                                                self.data[offset:offset+8])[0]
            offset += 8

            # 8. 解析 BITFIELD LENGTH (4 bytes)
            if len(self.data) < offset + 4:
                print("错误: BITFIELD LENGTH 数据不完整")
                return False
            self.bitfield_length = struct.unpack('>I',
                                                  self.data[offset:offset+4])[0]
            offset += 4

            # 9. 解析 BITFIELD (可变长度)
            if len(self.data) < offset + self.bitfield_length:
                print("错误: BITFIELD 数据不完整")
                return False
            self.bitfield = self.data[offset:offset+self.bitfield_length]
            self.bitfield_offset = offset
            offset += self.bitfield_length

            # 10. 解析 NUM IN-FLIGHT PIECE (4 bytes)
            if len(self.data) < offset + 4:
                print("错误: NUM IN-FLIGHT PIECE 数据不完整")
                return False
            self.num_inflight_pieces = struct.unpack('>I',
                                                      self.data[offset:offset+4])[0]
            offset += 4

            return True

        except struct.error as e:
            print(f"错误: 解析文件结构失败 - {e}")
            return False
        except Exception as e:
            print(f"错误: 解析文件时发生异常 - {e}")
            return False

    def is_download_complete(self):
        """
        判断下载是否完成

        根据 aria2 格式规范，下载完成需要满足：
        1. BITFIELD 中所有 bit 都是 1（所有 piece 都已下载）
        2. NUM IN-FLIGHT PIECE 为 0（没有正在下载的 piece）

        Returns:
            bool: True 表示下载完成，False 表示未完成或无法判断
        """
        if not self.bitfield or self.bitfield_length is None:
            return False

        # 检查 NUM IN-FLIGHT PIECE 是否为 0
        if self.num_inflight_pieces is None or self.num_inflight_pieces > 0:
            return False

        # 检查 bitfield 中所有 bit 是否都是 1
        # 计算需要的总 piece 数量
        if self.piece_length and self.total_length:
            expected_pieces = (self.total_length + self.piece_length - 1) // self.piece_length
            expected_bytes = (expected_pieces + 7) // 8  # 向上取整到字节

            # 检查 bitfield 的每个字节
            for i in range(min(expected_bytes, len(self.bitfield))):
                byte_val = self.bitfield[i]

                # 对于最后一个字节，只检查有效的 bit
                if i == expected_bytes - 1:
                    # 计算最后一个字节中有效的 bit 数量
                    valid_bits = expected_pieces % 8
                    if valid_bits == 0:
                        valid_bits = 8

                    # 创建 mask（例如：3 个有效 bit 的 mask 是 0b11100000）
                    mask = (0xFF << (8 - valid_bits)) & 0xFF
                    if (byte_val & mask) != mask:
                        return False
                else:
                    # 不是最后一个字节，检查是否所有 bit 都是 1
                    if byte_val != 0xFF:
                        return False

            return True

        # 如果没有 piece_length 或 total_length 信息，
        # 只能简单检查 bitfield 是否全为 0xFF
        return all(byte == 0xFF for byte in self.bitfield)

    def analyze_bitfield(self):
        """分析位图，计算下载进度"""
        if not self.bitfield:
            return None

        # 计算总 piece 数量
        if self.piece_length and self.total_length:
            total_pieces = (self.total_length + self.piece_length - 1) // self.piece_length
        else:
            # 如果没有 piece_length 信息，假设使用所有 bitfield bits
            total_pieces = self.bitfield_length * 8

        downloaded_pieces = 0

        # 遍历 bitfield 的每个字节
        for i in range(len(self.bitfield)):
            byte_val = self.bitfield[i]

            # 计算这个字节中需要检查的 bit 数量
            bits_in_byte = 8
            if i == len(self.bitfield) - 1:
                # 最后一个字节，可能不是完整的 8 bits
                remaining_bits = total_pieces - (i * 8)
                bits_in_byte = min(8, remaining_bits)

            # 统计已下载的 bit
            for bit_pos in range(bits_in_byte):
                if byte_val & (1 << (7 - bit_pos)):
                    downloaded_pieces += 1

        return {
            'total_pieces': total_pieces,
            'downloaded_pieces': downloaded_pieces,
            'remaining_pieces': total_pieces - downloaded_pieces,
            'progress_percent': (downloaded_pieces / total_pieces * 100) if total_pieces > 0 else 0,
            'is_complete': self.is_download_complete()
        }

    def get_download_file_info(self):
        """获取对应下载文件的信息"""
        # 去掉 .aria2 扩展名
        download_file = str(self.filepath).rsplit('.aria2', 1)[0]

        if os.path.exists(download_file):
            stat = os.stat(download_file)
            return {
                'exists': True,
                'path': download_file,
                'size': stat.st_size,
                'size_mb': stat.st_size / (1024 * 1024),
                'modified': datetime.fromtimestamp(stat.st_mtime)
            }
        else:
            return {
                'exists': False,
                'path': download_file
            }

    def check_download_sources(self):
        """检查是否存在下载源文件"""
        base_name = str(self.filepath).rsplit('.aria2', 1)[0]
        sources = []

        # 检查种子文件
        torrent_files = [
            f"{base_name}.torrent",
            f"{base_name}.aria2.torrent"
        ]
        for torrent in torrent_files:
            if os.path.exists(torrent):
                sources.append(('种子文件', torrent))

        # 检查 Metalink 文件
        metalink_files = [f"{base_name}.metalink", f"{base_name}.meta4"]
        for metalink in metalink_files:
            if os.path.exists(metalink):
                sources.append(('Metalink', metalink))

        # 检查会话文件
        session_files = [
            'aria2.session',
            os.path.expanduser('~/.aria2/aria2.session')
        ]
        for session in session_files:
            if os.path.exists(session):
                try:
                    with open(session, 'r') as f:
                        if os.path.basename(base_name) in f.read():
                            sources.append(('会话文件', session))
                            break
                except:
                    pass

        return sources

    def visualize_progress(self, width=50):
        """生成进度条可视化"""
        stats = self.analyze_bitfield()
        if not stats:
            return ""

        progress = stats['progress_percent']
        filled = int(width * progress / 100)
        bar = '█' * filled + '░' * (width - filled)
        return f"[{bar}] {progress:.1f}%"

    def visualize_bitfield_map(self, chunks=100):
        """生成位图的可视化地图"""
        if not self.bitfield:
            return ""

        result = []
        result.append("\n位图可视化 (1=已下载, 0=未下载):")
        result.append("=" * 80)

        bits = []
        for byte in self.bitfield:
            for bit_pos in range(8):
                bits.append('1' if byte & (1 << (7 - bit_pos)) else '0')

        # 按行显示
        chunk_size = max(1, len(bits) // chunks)
        for i in range(0, len(bits), 80):
            line = bits[i:i+80]
            bit_range = f"{i:4d}-{min(i+80, len(bits))-1:4d}"
            result.append(f"{bit_range}: {''.join(line)}")

        result.append("=" * 80)
        return '\n'.join(result)

    def generate_report(self):
        """生成完整的分析报告"""
        if not self.data:
            return "错误: 未加载数据"

        report = []
        report.append("=" * 80)
        report.append("aria2 下载状态分析报告".center(80))
        report.append("=" * 80)

        # 文件信息
        report.append("\n【文件信息】")
        report.append(f"  文件路径: {self.filepath}")
        report.append(f"  文件大小: {len(self.data)} 字节")

        stat = os.stat(self.filepath)
        report.append(f"  创建时间: {datetime.fromtimestamp(stat.st_ctime)}")
        report.append(f"  修改时间: {datetime.fromtimestamp(stat.st_mtime)}")

        # aria2 文件结构
        report.append("\n【aria2 文件结构】")
        report.append(f"  版本号: {self.version}")
        report.append(f"  扩展标志: 0x{self.extension:08x}" if self.extension is not None else "  扩展标志: 未知")

        if self.info_hash_length is not None:
            report.append(f"  INFO HASH 长度: {self.info_hash_length} 字节")
            if self.info_hash:
                hash_hex = self.info_hash.hex()
                report.append(f"  INFO HASH: {hash_hex[:40]}{'...' if len(hash_hex) > 40 else ''}")

        if self.piece_length:
            report.append(f"  分片大小: {self.piece_length:,} 字节 ({self.piece_length / (1024*1024):.2f} MB)")

        if self.total_length and self.total_length < 1e15:
            report.append(f"  预期总大小: {self.total_length:,} 字节 ({self.total_length / (1024*1024):.2f} MB)")

        if self.upload_length is not None:
            report.append(f"  已上传大小: {self.upload_length:,} 字节 ({self.upload_length / (1024*1024):.2f} MB)")

        if self.bitfield_length is not None:
            report.append(f"  位图长度: {self.bitfield_length} 字节")

        if self.bitfield_offset:
            report.append(f"  位图偏移: {self.bitfield_offset} (0x{self.bitfield_offset:02x})")

        if self.num_inflight_pieces is not None:
            report.append(f"  进行中分片数: {self.num_inflight_pieces}")

        # 下载进度
        stats = self.analyze_bitfield()
        if stats:
            report.append("\n【下载进度】")
            report.append(f"  总分片数: {stats['total_pieces']}")
            report.append(f"  已完成: {stats['downloaded_pieces']} 个分片")
            report.append(f"  未完成: {stats['remaining_pieces']} 个分片")
            report.append(f"  完成度: {stats['progress_percent']:.2f}%")
            report.append(f"\n  进度条: {self.visualize_progress()}")

            # 显示下载完成状态
            if stats['is_complete']:
                report.append(f"\n  ✅ 状态: 下载已完成")
                report.append(f"     - 所有分片已下载 (bitfield 全为 1)")
                report.append(f"     - 无进行中分片 (NUM_IN_FLIGHT = 0)")
            else:
                report.append(f"\n  ⏳ 状态: 下载未完成")
                if self.num_inflight_pieces and self.num_inflight_pieces > 0:
                    report.append(f"     - 有 {self.num_inflight_pieces} 个分片正在下载中")
                if stats['remaining_pieces'] > 0:
                    report.append(f"     - 还有 {stats['remaining_pieces']} 个分片未下载")

        # 对应的下载文件
        file_info = self.get_download_file_info()
        report.append("\n【下载文件状态】")

        if file_info['exists']:
            report.append(f"  文件路径: {file_info['path']}")
            report.append(f"  文件大小: {file_info['size']:,} 字节 ({file_info['size_mb']:.2f} MB)")
            report.append(f"  修改时间: {file_info['modified']}")

            # 计算实际下载进度（如果有分片信息）
            if stats and self.piece_length and self.piece_length > 0:
                expected_size = stats['downloaded_pieces'] * self.piece_length
                if expected_size > 0:
                    actual_progress = (file_info['size'] / expected_size) * 100
                    report.append(f"  文件完整性: {actual_progress:.1f}%")
        else:
            report.append(f"  状态: 下载文件不存在")
            report.append(f"  预期路径: {file_info['path']}")

        # 十六进制转储
        report.append("\n【十六进制内容】")
        for i in range(0, min(len(self.data), 128), 16):
            hex_part = ' '.join(f'{b:02x}' for b in self.data[i:i+16])
            ascii_part = ''.join(
                chr(b) if 32 <= b < 127 else '.'
                for b in self.data[i:i+16]
            )
            report.append(f"  {i:04x}: {hex_part:<48} {ascii_part}")

        if len(self.data) > 128:
            report.append(f"  ... (省略剩余 {len(self.data) - 128} 字节)")

        # 位图可视化（可选）
        if self.bitfield and len(self.bitfield) <= 100:
            report.append(self.visualize_bitfield_map())

        # 下载源检查
        sources = self.check_download_sources()
        report.append("\n【恢复可能性分析】")

        if sources:
            report.append(f"  ✅ 发现下载源文件，可以恢复下载")
            for source_type, source_path in sources:
                report.append(f"  • {source_type}: {os.path.basename(source_path)}")
        else:
            report.append(f"  ⚠️  未找到下载源文件（.torrent / .metalink / aria2.session）")
            report.append(f"  ⚠️  .aria2 文件不包含下载链接信息")
            report.append(f"  ⚠️  需要原始下载链接才能继续下载")

        # 操作建议
        report.append("\n【操作建议】")

        # 根据下载完成状态给出建议
        if stats and stats.get('is_complete'):
            report.append(f"  ✅ 下载已完成！")
            report.append(f"  ")
            report.append(f"  建议操作:")
            report.append(f"  1. 验证文件完整性（如果是 BT 下载）:")
            if sources and any('torrent' in s[0].lower() for s in sources):
                for source_type, source_path in sources:
                    if 'torrent' in source_type.lower():
                        report.append(f"     $ aria2c --check-integrity=true \"{source_path}\"")
                        break
            report.append(f"  2. 删除 .aria2 控制文件:")
            report.append(f"     $ rm \"{self.filepath}\"")
        else:
            # 下载未完成
            if sources:
                # 有下载源
                report.append(f"  ✓ 可以使用以下命令继续下载:")
                for source_type, source_path in sources:
                    if 'torrent' in source_type.lower():
                        report.append(f"  $ aria2c -c --check-integrity=true \"{source_path}\"")
                    else:
                        report.append(f"  $ aria2c -c \"{source_path}\"")
            else:
                # 没有下载源
                report.append(f"  ❌ 无法直接恢复，需要下载源信息")
                report.append(f"  ")
                report.append(f"  可能的解决方案:")
                report.append(f"  1. 查找原始下载链接（浏览器历史记录）")
                report.append(f"  2. 检查终端历史: history | grep aria2")
                report.append(f"  3. 查找种子文件: find ~ -name '*.torrent'")
                report.append(f"  4. 查看详细指南: cat aria2_resume_guide.md")
                report.append(f"  ")
                report.append(f"  如果找到下载链接，使用:")
                report.append(f"  $ aria2c -c \"<下载链接>\"")

        report.append("\n" + "=" * 80)

        return '\n'.join(report)


def main():
    """主函数"""
    if len(sys.argv) < 2:
        print("用法: python3 analyze_aria2.py <aria2文件路径>")
        print("\n示例:")
        print("  python3 analyze_aria2.py download.mp4.aria2")
        print("  python3 analyze_aria2.py *.aria2  # 分析所有 aria2 文件")
        sys.exit(1)

    # 支持通配符
    from glob import glob

    files = []
    for pattern in sys.argv[1:]:
        if '*' in pattern or '?' in pattern:
            files.extend(glob(pattern))
        else:
            files.append(pattern)

    if not files:
        print("错误: 未找到匹配的文件")
        sys.exit(1)

    # 分析每个文件
    for filepath in files:
        if not filepath.endswith('.aria2'):
            print(f"警告: 跳过非 aria2 文件 '{filepath}'")
            continue

        analyzer = Aria2Analyzer(filepath)

        if not analyzer.read_file():
            continue

        if not analyzer.parse():
            continue

        print(analyzer.generate_report())
        print("\n")


if __name__ == '__main__':
    main()