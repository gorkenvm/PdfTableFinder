from tablefinder.detect import inside_fraction, iou, pair_page


def test_iou_identical_and_disjoint():
    assert iou([0, 0, 10, 10], [0, 0, 10, 10]) == 1.0
    assert iou([0, 0, 10, 10], [20, 20, 30, 30]) == 0.0


def test_inside_fraction_is_share_of_first_box():
    assert inside_fraction([0, 0, 10, 10], [0, 0, 20, 20]) == 1.0
    assert inside_fraction([0, 0, 10, 10], [5, 0, 20, 20]) == 0.5


def test_matching_pair_is_both_and_keeps_docling_box():
    docling = [[100, 100, 200, 200]]
    pymu = [[101, 99, 201, 201]]
    assert pair_page(docling, pymu) == [(docling[0], "both")]


def test_unmatched_boxes_keep_their_own_detector():
    docling = [[0, 0, 100, 100]]
    pymu = [[300, 300, 400, 400]]
    assert pair_page(docling, pymu) == [
        ([0, 0, 100, 100], "docling"),
        ([300, 300, 400, 400], "pymupdf"),
    ]


def test_pymupdf_box_mostly_inside_docling_box_is_dropped():
    docling = [[0, 0, 100, 100]]
    pymu = [[10, 10, 60, 60]]  # IoU 0.25 (no match), 100% inside the Docling box
    assert pair_page(docling, pymu) == [([0, 0, 100, 100], "docling")]


def test_pymupdf_box_partly_inside_is_kept():
    docling = [[0, 0, 100, 100]]
    pymu = [[50, 50, 250, 250]]  # 25% of its area inside the Docling box
    assert pair_page(docling, pymu) == [
        ([0, 0, 100, 100], "docling"),
        ([50, 50, 250, 250], "pymupdf"),
    ]


def test_pairing_is_one_to_one():
    docling = [[0, 0, 100, 100], [0, 0, 100, 100]]
    pymu = [[0, 0, 100, 100]]
    kinds = sorted(found for _, found in pair_page(docling, pymu))
    assert kinds == ["both", "docling"]
