"""
test_algorithm_assumptions.py

Investigates algorithm edge cases and assumptions for:
1. Maximum Sum Subarray of Size K
2. Two Sum Target Pair
"""

def max_sub_array_of_size_k_original(k, arr):
    max_sum = 0
    window_sum = 0
    window_start = 0
    for window_end in range(len(arr)):
        window_sum += arr[window_end]
        if window_end >= k - 1:
            max_sum = max(max_sum, window_sum)
            window_sum -= arr[window_start]
            window_start += 1
    return max_sum

def max_sub_array_of_size_k_robust(k, arr):
    """
    Handles negative numbers by initializing max_sum to float('-inf')
    and handles k > len(arr).
    """
    if k > len(arr) or k <= 0 or not arr:
        return 0
    max_sum = float('-inf')
    window_sum = 0
    window_start = 0
    for window_end in range(len(arr)):
        window_sum += arr[window_end]
        if window_end >= k - 1:
            max_sum = max(max_sum, window_sum)
            window_sum -= arr[window_start]
            window_start += 1
    return max_sum

def has_target_pair_two_pointer(target, arr):
    """
    Standard two-pointer algorithm. REQUIRES arr to be sorted!
    """
    left, right = 0, len(arr) - 1
    while left < right:
        curr = arr[left] + arr[right]
        if curr == target:
            return 1
        elif curr < target:
            left += 1
        else:
            right -= 1
    return 0

def has_target_pair_hash_set(target, arr):
    """
    Hash set approach that works on ANY array (sorted or unsorted).
    """
    seen = set()
    for x in arr:
        if (target - x) in seen:
            return 1
        seen.add(x)
    return 0

def test_sliding_window_assumptions():
    print("=== SLIDING WINDOW ALGORITHM ASSUMPTIONS ===")
    
    # Original constraint check:
    # "Given an array of positive numbers and a positive number 'k'..."
    # Constraints: 1 <= arr.length <= 10^5, 1 <= arr[i] <= 10^4, 1 <= k <= arr.length
    
    # Test 1: Negative numbers [-5, -2, -3], k=2. Expected: -5
    neg_arr = [-5, -2, -3]
    k_neg = 2
    res_orig = max_sub_array_of_size_k_original(k_neg, neg_arr)
    res_robust = max_sub_array_of_size_k_robust(k_neg, neg_arr)
    print(f"1. Negative numbers [-5, -2, -3], k=2:")
    print(f"   Original starter code output: {res_orig} (Fails if negatives allowed, because max_sum=0)")
    print(f"   Robust code output: {res_robust} (Correct for negative arrays)")

    # Test 2: k equals array length
    arr2 = [2, 3, 4]
    k2 = 3
    print(f"2. k == len(arr) ([2, 3, 4], k=3): Original={max_sub_array_of_size_k_original(k2, arr2)}, Robust={max_sub_array_of_size_k_robust(k2, arr2)}")

    # Test 3: k exceeds array length
    arr3 = [2, 3]
    k3 = 5
    print(f"3. k > len(arr) ([2, 3], k=5): Original={max_sub_array_of_size_k_original(k3, arr3)}, Robust={max_sub_array_of_size_k_robust(k3, arr3)}")

    # Test 4: Array has one element
    arr4 = [5]
    k4 = 1
    print(f"4. Single element ([5], k=1): Original={max_sub_array_of_size_k_original(k4, arr4)}, Robust={max_sub_array_of_size_k_robust(k4, arr4)}")

    # Test 5: Repeated values
    arr5 = [4, 4, 4, 4]
    k5 = 2
    print(f"5. Repeated values ([4, 4, 4, 4], k=2): Original={max_sub_array_of_size_k_original(k5, arr5)}, Robust={max_sub_array_of_size_k_robust(k5, arr5)}")

def test_two_sum_assumptions():
    print("\n=== TWO SUM TARGET PAIR ASSUMPTIONS ===")
    
    # Problem statement: "Given a sorted array of integers and a target sum..."
    # Test 1: Unsorted array [7, 2, 15, 11], target=9
    unsorted = [7, 2, 15, 11]
    res_2ptr = has_target_pair_two_pointer(9, unsorted)
    res_hash = has_target_pair_hash_set(9, unsorted)
    print(f"1. Unsorted array [7, 2, 15, 11], target=9:")
    print(f"   Two-pointer on raw unsorted: {res_2ptr} (FAILS because two-pointer requires sorted order!)")
    print(f"   Hash set approach: {res_hash} (Passes on unsorted)")

    # Test 2: No valid pair
    res_nopair = has_target_pair_two_pointer(100, [1, 2, 3])
    print(f"2. No valid pair ([1, 2, 3], target=100): {res_nopair}")

    # Test 3: Duplicate elements [1, 3, 3, 4], target=6
    res_dup = has_target_pair_two_pointer(6, [1, 3, 3, 4])
    print(f"3. Duplicate elements ([1, 3, 3, 4], target=6): {res_dup}")

    # Test 4: Negative values [-3, -1, 0, 1, 3], target=0
    res_neg = has_target_pair_two_pointer(0, [-3, -1, 0, 1, 3])
    print(f"4. Negative values ([-3, -1, 0, 1, 3], target=0): {res_neg}")

    # Test 5: Smallest permitted array size [2, 7], target=9
    res_min = has_target_pair_two_pointer(9, [2, 7])
    print(f"5. Smallest array ([2, 7], target=9): {res_min}")

if __name__ == "__main__":
    test_sliding_window_assumptions()
    test_two_sum_assumptions()

