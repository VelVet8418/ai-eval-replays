# Why 30 disks with groups of six cannot meet the first window

This is a separate counting argument for a single [first window](initial.csv). It does not change the patch or any measured solver calls. No claim of a new mathematical theorem is intended.

Here v = b = 30, k = r = 6, L = 1 and U = 2. Suppose a binary incidence matrix X exists. Each disk shares a total of 30 incidences with the other 29 disks, so it has exactly one partner with overlap two. The exceptional disk pairs form a perfect matching.

## Contracting the pairs

There are exactly 15 rectangles, one for each matched disk pair. Count them again from the group side. Each group has total overlap 30 with 29 other groups. Its contribution to the doubled rectangle count is at least one, with equality only for 28 overlaps of one and one overlap of two. Indeed, each nonnegative integer t satisfies t(t−1)/2 ≥ t−1, with equality only for 1 and 2. The available doubled count of 30 forces equality in all 30 groups. Thus the groups also form matched pairs. Pair each matched disk pair with the two groups containing it. Each matched group pair has exactly two common disks, so this correspondence is bijective.

Write P and Q for the two permutation matrices swapping the partners, and J for an all-ones matrix of the indicated size. Then XXᵀ = 5I + J + P and XᵀX = 5I + J + Q. Associativity and the constant row and column sums give PX = XQ. Arrange X in 15 by 15 blocks of size two, with matched partner pairs on both axes and the corresponding pairs on the diagonal. Each block has equal row sums and equal column sums because of PX = XQ. Each diagonal block consists entirely of ones. An off-diagonal block cannot consist entirely of ones because the two disks there already share two groups.

The block row sums therefore form a 15 by 15 matrix M = 2I + A with A binary, zero diagonal and every row and column sum four. A matrix of these two-by-two blocks acts by its block row sums on vectors constant on each pair. Applied to XXᵀ and XᵀX this yields MMᵀ = MᵀM = 6I + 2J. Hence

    AAᵀ = AᵀA = 2I + 2J − 2(A + Aᵀ).

## A local contradiction

Regard A as a directed graph, with an arrow from i to j when A[i,j] = 1. There are no opposite arrows because a common-neighbor count cannot be negative. Two vertices linked by an arrow have no common successors and no common predecessors. Two distinct vertices with no arrow between them have exactly two common successors and two common predecessors.

Fix a vertex p. Its four successors O, four predecessors I and six non-neighbors R partition the other vertices. Within O there are no arrows because they share p as predecessor. Within I there are no arrows because they share p as successor. No arrow goes from I to O because this would give p and its predecessor a common successor.

Each vertex x in R points to a pair S(x) in O and receives arrows from a pair T(x) in I by comparison with p. The six S(x) are distinct. Any pair of O already has p as one common predecessor and can have only one more. Likewise the six T(x) are distinct. Each collection thus consists of all six pairs of its four-element set.

An arrow within R can only connect vertices whose S pairs are disjoint. So each vertex x in R has just one possible neighbor y in R, with S(y) the complement of S(x). If there were an arrow from x to y, vertex y would receive arrows from x and the two members of T(y). Its fourth predecessor must be in O. That predecessor cannot belong to S(y) because opposite arrows are forbidden. It must belong to S(x), which gives it and y a common predecessor x despite the arrow between them. This is impossible. Thus R contains no arrows.

Take complementary S(x) and S(y) again. Their two required common successors must both belong to I, since R contains no arrows and their successors in O are disjoint. Each sends arrows to two members of I, necessarily the complement of its T pair. Two common successors in I therefore require T(x) = T(y), contrary to distinctness. This contradiction excludes the window.
