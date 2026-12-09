import os
import sys

def solve():
    input_dir = os.environ.get("MAZE_INPUT_DIR", "/input")
    output_dir = os.environ.get("MAZE_OUTPUT_DIR", "/output")

    files = [f for f in os.listdir(input_dir) if f.endswith(".in")]
    if not files:
        return
    in_path = os.path.join(input_dir, files[0])
    out_path = os.path.join(output_dir, files[0][:-3] + ".out")

    with open(in_path, "rb") as f:
        data = f.read()

    pos = 0
    length = len(data)

    # Fast integer parser for header T
    while pos < length and data[pos] <= 32:
        pos += 1
    if pos >= length:
        return
    T = 0
    while pos < length and 48 <= data[pos] <= 57:
        T = T * 10 + (data[pos] - 48)
        pos += 1

    out_lines = []

    # Reusable buffers for BFS to avoid allocation overhead
    MAX_SIZE = 122 * 122 + 5
    dist1 = [-1] * MAX_SIZE
    dist2 = [-1] * MAX_SIZE

    # Translation table for bitset mask building
    trans_table = bytes.maketrans(b".SE#", b"1110")

    for k in range(T):
        while pos < length and data[pos] <= 32:
            pos += 1
        if pos >= length:
            break
        R = 0
        while pos < length and 48 <= data[pos] <= 57:
            R = R * 10 + (data[pos] - 48)
            pos += 1

        while pos < length and data[pos] <= 32:
            pos += 1
        C = 0
        while pos < length and 48 <= data[pos] <= 57:
            C = C * 10 + (data[pos] - 48)
            pos += 1

        while pos < length and data[pos] <= 32:
            pos += 1

        stride = C + 2
        grid_size = stride * (R + 2)
        grid = bytearray(b'#' * grid_size)

        segment_start = pos
        for r in range(1, R + 1):
            row_start = r * stride + 1
            end_pos = pos + C
            grid[row_start:row_start + C] = data[pos:end_pos]
            pos = end_pos
            while pos < length and data[pos] <= 32:
                pos += 1
        segment_end = pos

        # Locate S and E using data.find, then clear them to '.' in grid
        sub_data = data[segment_start:segment_end]
        s_off = sub_data.find(b'S')
        e_off = sub_data.find(b'E')

        # Map sub_data offsets back to grid positions
        def sub_to_grid(off):
            curr_pos = segment_start
            for r in range(1, R + 1):
                row_end = curr_pos + C
                if curr_pos <= segment_start + off < row_end:
                    col = (segment_start + off) - curr_pos
                    return r * stride + 1 + col
                curr_pos = row_end
                while curr_pos < length and data[curr_pos] <= 32:
                    curr_pos += 1
            return -1

        s_pos = sub_to_grid(s_off) if s_off != -1 else -1
        e_pos = sub_to_grid(e_off) if e_off != -1 else -1

        if s_pos != -1:
            grid[s_pos] = 46
        if e_pos != -1:
            grid[e_pos] = 46

        if s_pos == e_pos:
            out_lines.append(b"0")
            continue

        # Check density condition for bitset BFS
        total_cells = R * C
        if total_cells >= 1200:
            walls_count = sub_data.count(b'#')
            density = walls_count / total_cells
        else:
            density = 1.0

        if density < 0.45:
            # Bitset Bidirectional BFS Path (Level-based without dist dicts)
            open_mask = 0
            curr_p = segment_start
            for r in range(1, R + 1):
                row_bytes = data[curr_p:curr_p + C].translate(trans_table)
                row_int = int(row_bytes, 2)
                open_mask |= (row_int << (r * stride))
                curr_p += C
                while curr_p < length and data[curr_p] <= 32:
                    curr_p += 1

            s_r, s_c = divmod(s_pos, stride)
            s_bit_pos = s_r * stride + (C - 1 - (s_c - 1))

            e_r, e_c = divmod(e_pos, stride)
            e_bit_pos = e_r * stride + (C - 1 - (e_c - 1))

            f_front0 = 1 << s_bit_pos
            b_front0 = 1 << e_bit_pos

            levels_f = [f_front0]
            levels_b = [b_front0]

            visited_f = f_front0
            visited_b = b_front0

            ans = -1

            while levels_f and levels_b:
                if levels_f[-1].bit_count() <= levels_b[-1].bit_count():
                    curr_front = levels_f[-1]
                    nxt = ((curr_front << 1) | (curr_front >> 1) | (curr_front << stride) | (curr_front >> stride)) & open_mask
                    new_f = nxt & ~visited_f
                    if not new_f:
                        break

                    d_new = len(levels_f) # distance of new_f is current len(levels_f)
                    
                    # Check overlap with visited_b
                    overlap = new_f & visited_b
                    if overlap:
                        # find min k such that overlap & levels_b[k] != 0
                        for k_idx, lev_b in enumerate(levels_b):
                            if overlap & lev_b:
                                ans = d_new + k_idx
                                break
                        break

                    visited_f |= new_f
                    levels_f.append(new_f)
                else:
                    curr_front = levels_b[-1]
                    nxt = ((curr_front << 1) | (curr_front >> 1) | (curr_front << stride) | (curr_front >> stride)) & open_mask
                    new_b = nxt & ~visited_b
                    if not new_b:
                        break

                    d_new = len(levels_b)

                    # Check overlap with visited_f
                    overlap = new_b & visited_f
                    if overlap:
                        for k_idx, lev_f in enumerate(levels_f):
                            if overlap & lev_f:
                                ans = d_new + k_idx
                                break
                        break

                    visited_b |= new_b
                    levels_b.append(new_b)

            out_lines.append(str(ans).encode())
        else:
            # Queue Bidirectional BFS Path (Level Lists)
            base = k * 20000

            frontier1 = [s_pos]
            frontier2 = [e_pos]
            dist1[s_pos] = base
            dist2[e_pos] = base

            ans = -1

            l_grid = grid
            l_dist1 = dist1
            l_dist2 = dist2

            o1 = -stride
            o2 = stride
            o3 = -1
            o4 = 1

            while frontier1 and frontier2:
                if len(frontier1) <= len(frontier2):
                    next_frontier1 = []
                    found_ans = 1000000000
                    for curr in frontier1:
                        d_curr = l_dist1[curr] - base
                        if d_curr >= found_ans:
                            continue
                        d2_val = l_dist2[curr]
                        if d2_val >= base:
                            cost = d_curr + (d2_val - base)
                            if cost < found_ans:
                                found_ans = cost

                        # 1) nxt = curr - stride
                        nxt = curr + o1
                        if l_grid[nxt] == 46:
                            d2_nxt = l_dist2[nxt]
                            if d2_nxt >= base:
                                cost = d_curr + (d2_nxt - base) + 1
                                if cost < found_ans:
                                    found_ans = cost
                            if l_dist1[nxt] < base:
                                l_dist1[nxt] = base + d_curr + 1
                                next_frontier1.append(nxt)

                        # 2) nxt = curr + stride
                        nxt = curr + o2
                        if l_grid[nxt] == 46:
                            d2_nxt = l_dist2[nxt]
                            if d2_nxt >= base:
                                cost = d_curr + (d2_nxt - base) + 1
                                if cost < found_ans:
                                    found_ans = cost
                            if l_dist1[nxt] < base:
                                l_dist1[nxt] = base + d_curr + 1
                                next_frontier1.append(nxt)

                        # 3) nxt = curr - 1
                        nxt = curr + o3
                        if l_grid[nxt] == 46:
                            d2_nxt = l_dist2[nxt]
                            if d2_nxt >= base:
                                cost = d_curr + (d2_nxt - base) + 1
                                if cost < found_ans:
                                    found_ans = cost
                            if l_dist1[nxt] < base:
                                l_dist1[nxt] = base + d_curr + 1
                                next_frontier1.append(nxt)

                        # 4) nxt = curr + 1
                        nxt = curr + o4
                        if l_grid[nxt] == 46:
                            d2_nxt = l_dist2[nxt]
                            if d2_nxt >= base:
                                cost = d_curr + (d2_nxt - base) + 1
                                if cost < found_ans:
                                    found_ans = cost
                            if l_dist1[nxt] < base:
                                l_dist1[nxt] = base + d_curr + 1
                                next_frontier1.append(nxt)

                    if found_ans != 1000000000:
                        ans = found_ans
                        break
                    frontier1 = next_frontier1
                else:
                    next_frontier2 = []
                    found_ans = 1000000000
                    for curr in frontier2:
                        d_curr = l_dist2[curr] - base
                        if d_curr >= found_ans:
                            continue
                        d1_val = l_dist1[curr]
                        if d1_val >= base:
                            cost = d_curr + (d1_val - base)
                            if cost < found_ans:
                                found_ans = cost

                        # 1) nxt = curr - stride
                        nxt = curr + o1
                        if l_grid[nxt] == 46:
                            d1_nxt = l_dist1[nxt]
                            if d1_nxt >= base:
                                cost = d_curr + (d1_nxt - base) + 1
                                if cost < found_ans:
                                    found_ans = cost
                            if l_dist2[nxt] < base:
                                l_dist2[nxt] = base + d_curr + 1
                                next_frontier2.append(nxt)

                        # 2) nxt = curr + stride
                        nxt = curr + o2
                        if l_grid[nxt] == 46:
                            d1_nxt = l_dist1[nxt]
                            if d1_nxt >= base:
                                cost = d_curr + (d1_nxt - base) + 1
                                if cost < found_ans:
                                    found_ans = cost
                            if l_dist2[nxt] < base:
                                l_dist2[nxt] = base + d_curr + 1
                                next_frontier2.append(nxt)

                        # 3) nxt = curr - 1
                        nxt = curr + o3
                        if l_grid[nxt] == 46:
                            d1_nxt = l_dist1[nxt]
                            if d1_nxt >= base:
                                cost = d_curr + (d1_nxt - base) + 1
                                if cost < found_ans:
                                    found_ans = cost
                            if l_dist2[nxt] < base:
                                l_dist2[nxt] = base + d_curr + 1
                                next_frontier2.append(nxt)

                        # 4) nxt = curr + 1
                        nxt = curr + o4
                        if l_grid[nxt] == 46:
                            d1_nxt = l_dist1[nxt]
                            if d1_nxt >= base:
                                cost = d_curr + (d1_nxt - base) + 1
                                if cost < found_ans:
                                    found_ans = cost
                            if l_dist2[nxt] < base:
                                l_dist2[nxt] = base + d_curr + 1
                                next_frontier2.append(nxt)

                    if found_ans != 1000000000:
                        ans = found_ans
                        break
                    frontier2 = next_frontier2

            out_lines.append(str(ans).encode())

    with open(out_path, "wb") as f:
        f.write(b"\n".join(out_lines) + b"\n")

if __name__ == "__main__":
    solve()
